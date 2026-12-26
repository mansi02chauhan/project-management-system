from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Task
from .serializers import TaskSerializer
from .permissions import TaskPermission


class TaskViewSet(viewsets.ModelViewSet):

    serializer_class = TaskSerializer

    permission_classes = [
        IsAuthenticated,
        TaskPermission
    ]

    def get_queryset(self):

        user = self.request.user

        queryset = Task.objects.select_related(
            'project',
            'project__team',
            'created_by'
        ).prefetch_related(
            'assigned_to',
            'project__members'
        )

        if user.role == 'ADMIN':

            queryset = queryset.all()

        elif user.role == 'MANAGER':

            queryset = queryset.filter(
                project__team__manager=user
            )

        else:

            queryset = queryset.filter(
                Q(project__members=user) | Q(assigned_to=user)
            )

        # Filter by project
        project_id = self.request.query_params.get('project')

        if project_id:
            queryset = queryset.filter(project_id=project_id)

        # Filter by status
        status = self.request.query_params.get('status')

        if status:
            queryset = queryset.filter(status=status.upper())

        # Filter by priority
        priority = self.request.query_params.get('priority')

        if priority:
            queryset = queryset.filter(priority=priority.upper())

        # Filter by assigned employee
        assigned_to = self.request.query_params.get('assigned_to')

        if assigned_to:
            queryset = queryset.filter(
                assigned_to__id=assigned_to
            )

        return queryset.distinct().order_by('-created_at')

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)

        due_before = self.request.query_params.get('due_before')
        due_after = self.request.query_params.get('due_after')

        if due_before:
            try:
                date_value = parse_date(due_before)
            except ValueError:
                date_value = None

            if date_value is None:
                raise ValidationError({
                    'due_before': 'Use YYYY-MM-DD format.'
                })

            queryset = queryset.filter(due_date__lte=date_value)

        if due_after:
            try:
                date_value = parse_date(due_after)
            except ValueError:
                date_value = None

            if date_value is None:
                raise ValidationError({
                    'due_after': 'Use YYYY-MM-DD format.'
                })

            queryset = queryset.filter(due_date__gte=date_value)

        return queryset

    @action(detail=False, methods=['get'])
    def overdue(self, request):
        today = timezone.localdate()

        tasks = self.filter_queryset(self.get_queryset()).filter(
            due_date__lt=today
        ).exclude(status='COMPLETED')

        serializer = self.get_serializer(tasks, many=True)

        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        today = timezone.localdate()

        try:
            days = int(request.query_params.get('days', 7))
        except ValueError:
            raise ValidationError({
                'days': 'Days must be a valid integer.'
            })

        if days < 1 or days > 365:
            raise ValidationError({
                'days': 'Days must be between 1 and 365.'
            })

        last_date = today + timedelta(days=days)

        tasks = self.filter_queryset(self.get_queryset()).filter(
            due_date__gte=today,
            due_date__lte=last_date
        ).exclude(status='COMPLETED')

        serializer = self.get_serializer(tasks, many=True)

        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def due_today(self, request):
        today = timezone.localdate()

        tasks = self.filter_queryset(self.get_queryset()).filter(
            due_date=today
        ).exclude(status='COMPLETED')

        serializer = self.get_serializer(tasks, many=True)

        return Response(serializer.data)

    def perform_create(self, serializer):

        user = self.request.user

        project = serializer.validated_data['project']

        if user.role == 'MANAGER':

            if project.team.manager_id != user.id:
                raise PermissionDenied(
                    "You can only create tasks for your own team's projects."
                )

        elif user.role != 'ADMIN':

            raise PermissionDenied(
                "Only managers and admins can create tasks."
            )

        serializer.save(created_by=user)