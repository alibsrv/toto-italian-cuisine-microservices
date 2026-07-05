"""Serializers for registration.

The RegisterSerializer validates the incoming data the way the sequence
diagram's failure path expects: it rejects a duplicate email and a weak
password with clear messages before any user is created.
"""

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import CustomerProfile


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_email(self, value):
        # "An account with this email already exists" is the failure branch
        # from your sequence diagram.
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value

    def validate_password(self, value):
        # Runs Django's configured password validators (length, common, etc.).
        validate_password(value)
        return value

    def validate(self, attrs):
        # The two password entries must match.
        if attrs.get('password') != attrs.get('password2'):
            raise serializers.ValidationError({'password2': 'The two passwords do not match.'})
        return attrs

    def create(self, validated_data):
        # We use the email as the login username so customers log in with email.
        user = User.objects.create_user(
            username=validated_data['email'],
            email=validated_data['email'],
            password=validated_data['password'],   # hashed automatically
            first_name=validated_data['name'],
        )
        CustomerProfile.objects.create(
            user=user,
            phone=validated_data.get('phone', ''),
            address=validated_data.get('address', ''),
        )
        return user
