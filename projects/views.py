from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from .models import Project
from .serializers import ProjectSerializer
from .permissions import ProjectPermission


class ProjectViewSet(viewsets.ModelViewSet):

    serializer_class = ProjectSerializer

    permission_classes = [
        IsAuthenticated,
        ProjectPermission
    ]

    def get_queryset(self):

        user = self.request.user

        queryset = Project.objects.select_related(
            'team',
            'created_by'
        ).prefetch_related(
            'members'
        )

        if user.role == 'ADMIN':

            return queryset

        elif user.role == 'MANAGER':

            return queryset.filter(
                team__manager=user
            )

        else:

            return queryset.filter(
                members=user
            )

    def perform_create(self, serializer):

        user = self.request.user

        if user.role == 'MANAGER':
            serializer.save(created_by=user)

        elif user.role == 'ADMIN':
            serializer.save(created_by=user)

        else:
            raise PermissionDenied(
                "Only managers and admins can create projects."
            )