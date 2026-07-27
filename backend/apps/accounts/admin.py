from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import LoginHistory, User, UserSession


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ["username", "email", "role", "is_active", "is_mfa_required", "last_login"]
    list_filter = ["role", "is_active", "is_mfa_required"]
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("AWNOS RBAC", {"fields": ("role", "phone_number", "is_mfa_required")}),
    )


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    list_display = ["username_attempted", "user", "was_successful", "ip_address", "created_at"]
    list_filter = ["was_successful"]
    search_fields = ["username_attempted", "ip_address"]
    readonly_fields = [f.name for f in LoginHistory._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = ["user", "ip_address", "created_at", "last_seen_at", "revoked_at"]
    list_filter = ["revoked_at"]
    readonly_fields = [f.name for f in UserSession._meta.fields]

    def has_add_permission(self, request):
        return False
