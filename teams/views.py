from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from .models import Team
from .serializers import TeamSerializer
from .permissions import TeamPermission


class TeamViewSet(viewsets.ModelViewSet):

    serializer_class = TeamSerializer

    permission_classes = [
        IsAuthenticated,
        TeamPermission
    ]

    def get_queryset(self):

        user = self.request.user

        if user.role == 'ADMIN':
            return Team.objects.all().prefetch_related('members')

        if user.role == 'MANAGER':
            return Team.objects.filter(
                manager=user
            ).prefetch_related('members')

        return Team.objects.filter(
            members=user
        ).prefetch_related('members')

    def perform_create(self, serializer):

        user = self.request.user

        if user.role == 'MANAGER':
            serializer.save(manager=user)

        elif user.role == 'ADMIN':
            serializer.save()

        else:
            raise PermissionDenied(
                "Only managers and admins can create teams."
            )

    def perform_update(self, serializer):

        user = self.request.user

        if user.role == 'MANAGER':
            serializer.save(manager=user)

        else:
            serializer.save()