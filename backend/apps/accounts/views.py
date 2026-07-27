from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import LoginHistory, User, UserSession
from apps.accounts.rbac import IsAdminOrAbove
from apps.accounts.serializers import (
    ChangePasswordSerializer,
    LoginHistorySerializer,
    LogoutSerializer,
    MeUpdateSerializer,
    MFASetupResponseSerializer,
    MFAVerifySerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    TokenObtainSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserSessionSerializer,
)
from apps.accounts.services import AuthService, MFAService, PasswordResetService, get_client_ip
from apps.audit.services import log_action


class TokenObtainView(APIView):
    """Username + password (+ MFA code if enabled) -> JWT access/refresh pair."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = TokenObtainSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        tokens = AuthService.issue_tokens(user, request)
        return Response(tokens, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        jti = None
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            jti = token.get("jti")
            token.blacklist()
        except TokenError:
            pass

        if jti:
            UserSession.objects.filter(user=request.user, refresh_token_jti=jti).update(
                revoked_at=timezone.now()
            )

        log_action(
            actor=request.user,
            action="auth.logout",
            resource_type="User",
            resource_id=str(request.user.pk),
            request=request,
        )
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MFASetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = MFAService.begin_setup(request.user)
        return Response(MFASetupResponseSerializer(data).data)


class MFAVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MFAVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        confirmed = MFAService.confirm_setup(request.user, serializer.validated_data["token"])
        if not confirmed:
            return Response({"detail": "Invalid or expired MFA code."}, status=status.HTTP_400_BAD_REQUEST)
        log_action(actor=request.user, action="auth.mfa_enabled", resource_type="User", resource_id=str(request.user.pk), request=request)
        return Response({"detail": "MFA enabled."})


class MFADisableView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        MFAService.disable(request.user)
        log_action(actor=request.user, action="auth.mfa_disabled", resource_type="User", resource_id=str(request.user.pk), request=request)
        return Response({"detail": "MFA disabled."})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PasswordResetService.request_reset(serializer.validated_data["email"])
        # Always return 200 to avoid leaking which emails are registered.
        return Response({"detail": "If that email is registered, a reset link has been sent."})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ok = PasswordResetService.confirm_reset(
            serializer.validated_data["uid"],
            serializer.validated_data["token"],
            serializer.validated_data["new_password"],
        )
        if not ok:
            return Response({"detail": "Invalid or expired reset link."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Password has been reset."})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        log_action(actor=request.user, action="auth.password_changed", resource_type="User", resource_id=str(request.user.pk), request=request)
        return Response({"detail": "Password changed."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = MeUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class SessionListView(generics.ListAPIView):
    serializer_class = UserSessionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return UserSession.objects.filter(user=self.request.user).order_by("-created_at")


class SessionRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, session_id: int):
        session = get_object_or_404(UserSession, pk=session_id, user=request.user)
        AuthService.revoke_session(session, actor=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginHistoryListView(generics.ListAPIView):
    serializer_class = LoginHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role in {"super_admin", "administrator"}:
            return LoginHistory.objects.all().order_by("-created_at")
        return LoginHistory.objects.filter(user=self.request.user).order_by("-created_at")


class UserViewSet(viewsets.ModelViewSet):
    """Admin-managed user directory. Self-service profile editing goes
    through MeView instead.
    """

    queryset = User.objects.all().order_by("username")
    permission_classes = [IsAdminOrAbove]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "date_joined", "last_login"]

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer

    def perform_create(self, serializer):
        user = serializer.save()
        log_action(actor=self.request.user, action="user.created", resource_type="User", resource_id=str(user.pk), request=self.request)

    def perform_update(self, serializer):
        user = serializer.save()
        log_action(actor=self.request.user, action="user.updated", resource_type="User", resource_id=str(user.pk), request=self.request)

    def perform_destroy(self, instance):
        resource_id = str(instance.pk)
        instance.delete()
        log_action(actor=self.request.user, action="user.deleted", resource_type="User", resource_id=resource_id, request=self.request)
