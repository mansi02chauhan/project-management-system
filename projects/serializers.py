from rest_framework import serializers
from .models import Project
from accounts.models import User


class ProjectSerializer(serializers.ModelSerializer):

    team_name = serializers.CharField(
        source='team.name',
        read_only=True
    )

    created_by_name = serializers.CharField(
        source='created_by.username',
        read_only=True
    )

    member_names = serializers.SerializerMethodField()

    class Meta:

        model = Project

        fields = [
            'id',
            'name',
            'description',
            'team',
            'team_name',
            'members',
            'member_names',
            'created_by',
            'created_by_name',
            'start_date',
            'end_date',
            'status',
            'created_at',
            'updated_at'
        ]

        read_only_fields = [
            'id',
            'created_by',
            'created_at',
            'updated_at'
        ]

    def get_member_names(self, obj):

        return [
            member.username
            for member in obj.members.all()
        ]

    def validate(self, attrs):

        team = attrs.get(
            'team',
            getattr(self.instance, 'team', None)
        )

        start_date = attrs.get(
            'start_date',
            getattr(self.instance, 'start_date', None)
        )

        end_date = attrs.get(
            'end_date',
            getattr(self.instance, 'end_date', None)
        )

        members = attrs.get('members')

        request = self.context.get('request')
        user = request.user

        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                "End date cannot be before start date."
            )

        if team and user.role == 'MANAGER':
            if team.manager_id != user.id:
                raise serializers.ValidationError(
                    "You can only create projects for your own teams."
                )

        if members is not None:

            for member in members:

                if member.role != 'EMPLOYEE':
                    raise serializers.ValidationError(
                        f"{member.username} is not an employee."
                    )

                if not team.members.filter(
                    id=member.id
                ).exists():
                    raise serializers.ValidationError(
                        f"{member.username} is not a member of this team."
                    )

        return attrs