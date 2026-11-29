import re

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import User

ASSIGNABLE_ROLES = ['auditor', 'technician']
USERNAME_RE = re.compile(r'^[A-Za-z0-9_.@+-]+$')


def validate_new_password(value):
    if not 12 <= len(value) <= 128:
        raise serializers.ValidationError('Password must be 12 to 128 characters.')
    if any(ch.isspace() for ch in value):
        raise serializers.ValidationError('Password must not contain spaces.')
    validate_password(value)   # Django's validators (common, all-numeric, ...)
    return value


class UserCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, validators=[validate_new_password])
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES)

    def validate_username(self, value):
        if not USERNAME_RE.match(value):
            raise serializers.ValidationError('Use letters, digits and . _ @ + - only.')
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('A user with that username already exists.')
        return value


class UserUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError('Provide role and/or is_active.')
        return attrs


class PasswordResetSerializer(serializers.Serializer):
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, validators=[validate_new_password])