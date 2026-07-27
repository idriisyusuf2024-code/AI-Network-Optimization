from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    ChangePasswordView,
    LoginHistoryListView,
    LogoutView,
    MeView,
    MFADisableView,
    MFASetupView,
    MFAVerifyView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    SessionListView,
    SessionRevokeView,
    TokenObtainView,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")

auth_urlpatterns = [
    path("token/", TokenObtainView.as_view(), name="token-obtain"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("mfa/setup/", MFASetupView.as_view(), name="mfa-setup"),
    path("mfa/verify/", MFAVerifyView.as_view(), name="mfa-verify"),
    path("mfa/disable/", MFADisableView.as_view(), name="mfa-disable"),
    path("password-reset/request/", PasswordResetRequestView.as_view(), name="password-reset-request"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("sessions/", SessionListView.as_view(), name="session-list"),
    path("sessions/<int:session_id>/", SessionRevokeView.as_view(), name="session-revoke"),
    path("login-history/", LoginHistoryListView.as_view(), name="login-history"),
    path("me/", MeView.as_view(), name="me"),
]

# Split so apps.api.urls can mount auth endpoints under /auth/ and the
# user-management router at the API root (/users/) separately.
urlpatterns = auth_urlpatterns + router.urls
