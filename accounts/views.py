from django.contrib.auth import authenticate
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


def user_payload(user):
    return {'id': user.id, 'username': user.username, 'role': user.role}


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