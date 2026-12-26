from rest_framework import serializers
from .models import Comment


class CommentSerializer(serializers.ModelSerializer):

    username = serializers.CharField(
        source='user.username',
        read_only=True
    )

    task_title = serializers.CharField(
        source='task.title',
        read_only=True
    )

    class Meta:

        model = Comment

        fields = [
            'id',
            'task',
            'task_title',
            'user',
            'username',
            'content',
            'created_at',
            'updated_at'
        ]

        read_only_fields = [
            'id',
            'user',
            'created_at',
            'updated_at'
        ]

    def validate_task(self, task):

        # New comments are checked in the view's perform_create. This stops
        # an edit from moving a comment to a task the user cannot access.
        if not self.instance:
            return task

        user = self.context['request'].user

        allowed = (
            user.role == 'ADMIN'
            or task.project.team.manager_id == user.id
            or task.project.members.filter(id=user.id).exists()
            or task.assigned_to.filter(id=user.id).exists()
        )

        if not allowed:
            raise serializers.ValidationError(
                "You do not have access to this task."
            )

        return task

    def validate_content(self, value):

        if not value.strip():
            raise serializers.ValidationError(
                "Comment cannot be empty."
            )

        return value