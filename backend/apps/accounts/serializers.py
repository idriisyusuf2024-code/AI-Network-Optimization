from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.accounts.models import LoginHistory, User, UserSession
from apps.accounts.services import MFAService


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone_number",
            "is_active",
            "is_mfa_required",
            "date_joined",
            "last_login",
        ]
        read_only_fields = ["id", "date_joined", "last_login"]


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone_number",
            "password",
            "is_active",
            "is_mfa_required",
        ]
        read_only_fields = ["id"]

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class MeUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone_number"]


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value


class TokenObtainSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    otp_token = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        request = self.context["request"]
        user = authenticate(request=request, username=attrs["username"], password=attrs["password"])

        if user is None:
            from apps.accounts.services import AuthService

            AuthService.record_login_attempt(
                request, attrs["username"], success=False, reason="invalid_credentials"
            )
            raise serializers.ValidationError("Invalid username or password.")

        if not user.is_active:
            raise serializers.ValidationError("This account is disabled.")

        if MFAService.is_mfa_enabled(user):
            otp_token = attrs.get("otp_token")
            if not otp_token:
                raise serializers.ValidationError({"otp_token": "MFA code is required for this account."})
            if not MFAService.verify_token(user, otp_token):
                from apps.accounts.services import AuthService

                AuthService.record_login_attempt(
                    request, attrs["username"], user=user, success=False, reason="invalid_mfa"
                )
                raise serializers.ValidationError({"otp_token": "Invalid MFA code."})

        attrs["user"] = user
        return attrs


class MFASetupResponseSerializer(serializers.Serializer):
    otpauth_url = serializers.CharField()
    qr_code_base64 = serializers.CharField()


class MFAVerifySerializer(serializers.Serializer):
    token = serializers.CharField()


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(validators=[validate_password])


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class UserSessionSerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = UserSession
        fields = ["id", "ip_address", "user_agent", "created_at", "last_seen_at", "revoked_at", "is_active"]


class LoginHistorySerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = LoginHistory
        fields = [
            "id",
            "username",
            "username_attempted",
            "ip_address",
            "user_agent",
            "was_successful",
            "failure_reason",
            "created_at",
        ]
