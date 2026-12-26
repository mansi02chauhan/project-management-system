from rest_framework.permissions import BasePermission, SAFE_METHODS


class TaskPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if request.user.role == 'ADMIN':
            return True

        if request.method in SAFE_METHODS:
            return True

        return request.user.role == 'MANAGER'

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if request.method in SAFE_METHODS:

            if obj.project.team.manager_id == user.id:
                return True

            return (
                obj.project.members.filter(id=user.id).exists()
                or obj.assigned_to.filter(id=user.id).exists()
            )

        return (
            user.role == 'MANAGER'
            and obj.project.team.manager_id == user.id
        )