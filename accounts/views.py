from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import IsAdmin
from .serializers import PasswordResetSerializer, UserCreateSerializer, UserUpdateSerializer


def user_payload(user):
    return {'id': user.id, 'username': user.username, 'role': user.role}


def user_admin_payload(user):
    return {**user_payload(user), 'is_active': user.is_active,
            'date_joined': user.date_joined, 'last_login': user.last_login}


class LoginView(APIView):
    authentication_classes = []   # a stale token must not block logging in
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        username = data.get('username')
        password = data.get('password')
        if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
            return Response({'detail': 'Username and password are required.'}, status=400)

        # authenticate() returns None for a wrong password AND for an inactive user.
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response({'detail': 'Invalid username or password.'}, status=401)

        token, _ = Token.objects.get_or_create(user=user)
        return Response({'token': token.key, 'user': user_payload(user)})


class LogoutView(APIView):
    def post(self, request):
        request.auth.delete()   # request.auth is the Token row; deleting it ends the session
        return Response(status=204)


class MeView(APIView):
    def get(self, request):
        return Response(user_payload(request.user))


# ---- user administration (admin only) ----

class UserListCreateView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response([user_admin_payload(u) for u in User.objects.order_by('username')])

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=d['username'], password=d['password'], role=d['role'])
        except IntegrityError:   # two admins creating the same name at once
            return Response({'username': ['A user with that username already exists.']}, status=400)
        return Response(user_admin_payload(user), status=201)


def _protected_target_response(request, target):
    """Return an error Response if this account may not be changed, else None."""
    if target.pk == request.user.pk:
        return Response({'detail': 'You cannot change your own account here.'}, status=403)
    if target.role == User.Role.ADMIN:
        return Response({'detail': 'Admin accounts cannot be changed here.'}, status=403)
    return None


class UserDetailView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        target = User.objects.filter(pk=pk).first()
        if target is None:
            return Response({'detail': 'User not found.'}, status=404)
        blocked = _protected_target_response(request, target)
        if blocked:
            return blocked

        serializer = UserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        if 'role' in d:
            target.role = d['role']
        if 'is_active' in d:
            target.is_active = d['is_active']
        target.save(update_fields=['role', 'is_active'])
        return Response(user_admin_payload(target))


class UserPasswordView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        target = User.objects.filter(pk=pk).first()
        if target is None:
            return Response({'detail': 'User not found.'}, status=404)
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target.set_password(serializer.validated_data['password'])
        target.save(update_fields=['password'])
        if target.pk != request.user.pk:
            Token.objects.filter(user=target).delete()   # force re-login
        return Response(status=204)