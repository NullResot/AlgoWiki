from rest_framework.exceptions import APIException
from rest_framework.permissions import BasePermission

from .models import Category, User


class BookmarkAccountChanged(APIException):
    status_code = 409
    default_detail = "当前账号已变化，请重新确认收藏。"
    default_code = "bookmark_account_changed"


def check_bookmark_account(request, *, required=False):
    """The account is only a guard against stale tabs. Always write as request.user."""
    values = request.query_params if request.method == "DELETE" else request.data
    if not isinstance(values, dict) or "account" not in values:
        if required:
            raise BookmarkAccountChanged()
        return  # Existing clients omit the account when toggling a bookmark.
    if str(values["account"]) != str(request.user.pk):
        raise BookmarkAccountChanged()


class AuthenticatedAndNotBanned(BasePermission):
    message = "You must be authenticated and not banned."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and not user.is_banned)


class AdminOrSuperAdmin(BasePermission):
    message = "Admin role required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and not user.is_banned
            and user.role in {User.Role.ADMIN, User.Role.SUPERADMIN}
        )


class SuperAdminOnly(BasePermission):
    message = "Super admin role required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and not user.is_banned
            and user.role == User.Role.SUPERADMIN
        )


def can_moderate_category(user, category: Category | None) -> bool:
    if not user or not user.is_authenticated or not user.is_active or user.is_banned:
        return False

    if user.role in {User.Role.ADMIN, User.Role.SUPERADMIN}:
        return True

    if user.role == User.Role.SCHOOL and category:
        return category.moderation_scope == Category.ModerationScope.SCHOOL

    return False


def is_normal_authenticated_user(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and not user.is_banned)
