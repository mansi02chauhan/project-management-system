from rest_framework import serializers
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        min_length=8
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'password',
            'first_name',
            'last_name',
            'phone',
            'role'
        ]

    def create(self, validated_data):

        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            phone=validated_data.get('phone'),
            role=validated_data.get('role', 'EMPLOYEE')
        )

        return user


class UserProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'phone',
            'role',
            'created_at'
        ]

        read_only_fields = ['id', 'role', 'created_at']


class ChangePasswordSerializer(serializers.Serializer):

    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, password):

        if not self.context['request'].user.check_password(password):
            raise serializers.ValidationError("Your current password is incorrect.")

        return password

    def validate(self, data):

        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError(
                {'confirm_password': 'The new passwords do not match.'}
            )

        if data['new_password'] == data['current_password']:
            raise serializers.ValidationError(
                {'new_password': 'Choose a password different from your current one.'}
            )

        try:
            validate_password(data['new_password'], self.context['request'].user)
        except ValidationError as error:
            raise serializers.ValidationError({'new_password': list(error.messages)})

        return data


class UserOptionSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = ['id', 'username', 'role']


class UserRoleSerializer(serializers.ModelSerializer):
    """Used by admins to add and update users."""

    password = serializers.CharField(
        write_only=True,
        required=False,
        min_length=8
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'phone',
            'role',
            'password',
            'is_superuser'
        ]
        read_only_fields = ['id', 'is_superuser']

    def validate_role(self, role):

        user = self.instance

        if user and role != user.role:

            if user.is_superuser:
                raise serializers.ValidationError("A superuser is always an admin.")

            if user == self.context['request'].user:
                raise serializers.ValidationError("You cannot change your own role.")

        return role

    def validate(self, data):

        if not self.instance and not data.get('password'):
            raise serializers.ValidationError(
                {'password': 'A password is required for a new user.'}
            )

        return data

    def create(self, validated_data):

        return User.objects.create_user(**validated_data)

    def update(self, instance, validated_data):

        password = validated_data.pop('password', None)

        if password:
            instance.set_password(password)

        return super().update(instance, validated_data)
