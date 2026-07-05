"""Permission helpers for role-based access."""

from rest_framework import permissions


class IsStaffOrReadOnly(permissions.BasePermission):
    """Anyone may read (GET/HEAD/OPTIONS). Only restaurant staff (is_staff)
    may create, update, or delete. Used to make menu management manager-only
    while customers can still browse the menu."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)
