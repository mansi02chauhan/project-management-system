from django.utils import timezone
from rest_framework import serializers
from .models import Task
from accounts.models import User


class TaskSerializer(serializers.ModelSerializer):

    project_name = serializers.CharField(
        source='project.name',
        read_only=True
    )

    assigned_names = serializers.SerializerMethodField()

    created_by_name = serializers.CharField(
        source='created_by.username',
        read_only=True
    )

    is_overdue = serializers.SerializerMethodField()
    overdue_days = serializers.SerializerMethodField()

    class Meta:

        model = Task

        fields = [
            'id',
            'title',
            'description',
            'project',
            'project_name',
            'assigned_to',
            'assigned_names',
            'created_by',
            'created_by_name',
            'status',
            'priority',
            'due_date',
            'is_overdue',
            'overdue_days',
            'created_at',
            'updated_at'
        ]

        read_only_fields = [
            'id',
            'created_by',
            'created_at',
            'updated_at'
        ]

    def get_assigned_names(self, obj):

        return [
            user.username
            for user in obj.assigned_to.all()
        ]

    def get_is_overdue(self, obj):
        today = timezone.localdate()

        return (
            obj.due_date is not None
            and obj.due_date < today
            and obj.status != 'COMPLETED'
        )

    def get_overdue_days(self, obj):
        today = timezone.localdate()

        if (
            obj.due_date
            and obj.due_date < today
            and obj.status != 'COMPLETED'
        ):
            return (today - obj.due_date).days

        return 0

    def validate_due_date(self, due_date):

        # An overdue task can still be edited if its deadline is unchanged.
        changed = not self.instance or due_date != self.instance.due_date

        if changed and due_date < timezone.localdate():
            raise serializers.ValidationError(
                "Due date cannot be in the past."
            )

        return due_date

    def validate(self, attrs):

        project = attrs.get(
            'project',
            getattr(self.instance, 'project', None)
        )

        due_date = attrs.get(
            'due_date',
            self.instance.due_date if self.instance else None
        )

        # Like the past date rule, only check the project dates when the
        # deadline or project changes, so the status can always be updated.
        changed = not self.instance or (
            due_date != self.instance.due_date
            or project != self.instance.project
        )

        if changed and project and due_date:
            if project.start_date and due_date < project.start_date:
                raise serializers.ValidationError({
                    'due_date': 'Due date cannot be before the project start date.'
                })

            if project.end_date and due_date > project.end_date:
                raise serializers.ValidationError({
                    'due_date': 'Due date cannot be after the project end date.'
                })

        assigned_to = attrs.get('assigned_to')

        if project and assigned_to is not None:

            for employee in assigned_to:

                if employee.role != 'EMPLOYEE':
                    raise serializers.ValidationError(
                        f"{employee.username} is not an employee."
                    )

                if not project.members.filter(
                    id=employee.id
                ).exists():
                    raise serializers.ValidationError(
                        f"{employee.username} is not a member of this project."
                    )

        return attrs