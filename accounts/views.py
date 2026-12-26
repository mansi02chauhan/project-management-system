from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken
)
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model

from .serializers import (
    RegisterSerializer,
    UserProfileSerializer,
    UserOptionSerializer,
    UserRoleSerializer,
    ChangePasswordSerializer
)


class RegisterView(generics.CreateAPIView):

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def perform_create(self, serializer):
        serializer.save(role='EMPLOYEE')


class ProfileView(generics.RetrieveUpdateAPIView):

    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])

        # Sign out every session, including this one.
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)

        return Response({'message': 'Password changed'})


class IsManagerOrAdmin(BasePermission):

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role in ['ADMIN', 'MANAGER']
        )


class IsAdminRole(BasePermission):

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'ADMIN'


class UserListView(generics.ListAPIView):
    """Employees to pick as members, or ?role=manager for possible managers."""

    serializer_class = UserOptionSerializer
    permission_classes = [IsManagerOrAdmin]

    def get_queryset(self):
        if self.request.query_params.get('role') == 'manager':
            roles = ['MANAGER', 'ADMIN']
        else:
            roles = ['EMPLOYEE']

        return get_user_model().objects.filter(
            is_active=True,
            role__in=roles
        ).order_by('username')


class UserRoleListView(generics.ListCreateAPIView):

    queryset = get_user_model().objects.order_by('username')
    serializer_class = UserRoleSerializer
    permission_classes = [IsAdminRole]


class UserRoleUpdateView(generics.UpdateAPIView, generics.DestroyAPIView):

    queryset = get_user_model().objects.all()
    serializer_class = UserRoleSerializer
    permission_classes = [IsAdminRole]
    http_method_names = ['patch', 'delete']

    def perform_update(self, serializer):

        if serializer.instance.is_superuser and not self.request.user.is_superuser:
            raise PermissionDenied("Only a superuser can edit a superuser.")

        serializer.save()

    def perform_destroy(self, instance):

        if instance == self.request.user:
            raise PermissionDenied("You cannot delete your own account.")

        if instance.is_superuser:
            raise PermissionDenied("Superusers cannot be deleted here.")

        instance.delete()


class LogoutView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        try:
            refresh_token = request.data.get('refresh')

            if not refresh_token:
                return Response(
                    {'error': 'Refresh token is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response(
                {'message': 'Logout successful'},
                status=status.HTTP_200_OK
            )

        except Exception:
            return Response(
                {'error': 'Invalid or expired refresh token'},
                status=status.HTTP_400_BAD_REQUEST
            )