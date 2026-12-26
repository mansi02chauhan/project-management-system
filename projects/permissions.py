from rest_framework.permissions import BasePermission, SAFE_METHODS


class ProjectPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return True

        return request.user.role in ['ADMIN', 'MANAGER']

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if request.method in SAFE_METHODS:

            if obj.team.manager_id == user.id:
                return True

            return obj.members.filter(
                id=user.id
            ).exists()

        return obj.team.manager_id == user.id