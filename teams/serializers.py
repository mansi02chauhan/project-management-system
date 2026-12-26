from rest_framework import serializers
from .models import Team
from accounts.models import User


class TeamSerializer(serializers.ModelSerializer):

    manager_name = serializers.CharField(
        source='manager.username',
        read_only=True
    )

    members = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.all(),
        required=False
    )

    member_names = serializers.SerializerMethodField()

    class Meta:
        model = Team

        fields = [
            'id',
            'name',
            'description',
            'manager',
            'manager_name',
            'members',
            'member_names',
            'created_at',
            'updated_at'
        ]

        read_only_fields = [
            'id',
            'created_at',
            'updated_at'
        ]

    def validate_manager(self, manager):

        if manager and manager.role not in ['MANAGER', 'ADMIN']:
            raise serializers.ValidationError(
                f"{manager.username} is not a manager or admin."
            )

        return manager

    def validate_members(self, members):

        for member in members:
            if member.role != 'EMPLOYEE':
                raise serializers.ValidationError(
                    f"{member.username} is not an employee."
                )

        return members

    def get_member_names(self, obj):

        return [
            member.username
            for member in obj.members.all()
        ]