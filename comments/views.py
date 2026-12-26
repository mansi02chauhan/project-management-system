from django.db.models import Q
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from .models import Comment
from .serializers import CommentSerializer
from .permissions import CommentPermission


class CommentViewSet(viewsets.ModelViewSet):

    serializer_class = CommentSerializer

    permission_classes = [
        IsAuthenticated,
        CommentPermission
    ]

    def get_queryset(self):

        user = self.request.user

        queryset = Comment.objects.select_related(
            'user',
            'task',
            'task__project'
        )

        # Admins see every comment. Others see comments on tasks of teams
        # they lead, projects they belong to, or tasks assigned to them.
        if user.role != 'ADMIN':
            queryset = queryset.filter(
                Q(task__project__team__manager=user)
                | Q(task__project__members=user)
                | Q(task__assigned_to=user)
            )

        task_id = self.request.query_params.get('task')

        if task_id and task_id.isdigit():
            queryset = queryset.filter(task_id=task_id)

        return queryset.distinct().order_by('created_at', 'id')

    def perform_create(self, serializer):

        user = self.request.user
        task = serializer.validated_data['task']

        if user.role != 'ADMIN':

            is_project_member = task.project.members.filter(
                id=user.id
            ).exists()

            is_assigned = task.assigned_to.filter(
                id=user.id
            ).exists()

            is_manager = task.project.team.manager_id == user.id

            if not (is_project_member or is_assigned or is_manager):

                raise PermissionDenied(
                    "You cannot comment on this task."
                )

        serializer.save(user=user)
