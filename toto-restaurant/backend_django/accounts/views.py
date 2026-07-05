"""Authentication endpoints.

  POST /api/auth/register/  -> create account, return an auth token
  POST /api/auth/login/     -> authenticate, return an auth token
  GET  /api/auth/me/        -> return the logged-in customer's profile

The token returned here is what the frontend stores and sends back as
`Authorization: Token <key>` on later requests (e.g. placing an order).
"""

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .serializers import RegisterSerializer


def _payload(user, token):
    """Shape the response the frontend expects after register/login."""
    profile = getattr(user, 'profile', None)
    role = profile.role if profile else 'customer'
    return {
        'token': token.key,
        'user': {
            'id': user.id,
            'name': user.first_name,
            'email': user.email,
            'phone': profile.phone if profile else '',
            'address': profile.address if profile else '',
            'role': role,
            'is_staff': user.is_staff,
            'loyalty_points': profile.loyalty_points if profile else 0,
        },
    }


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        # 400 with a per-field error dict — this is the failure branch.
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    user = serializer.save()
    token, _ = Token.objects.get_or_create(user=user)
    return Response(_payload(user, token), status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    email = request.data.get('email', '')
    password = request.data.get('password', '')
    # Customers register with username == email, so try that first.
    user = authenticate(username=email, password=password)
    if user is None:
        # Seeded staff accounts (admin, chef, driver) have a short username
        # but an email on file — let them log in with that email too.
        match = User.objects.filter(email__iexact=email).first()
        if match is not None:
            user = authenticate(username=match.username, password=password)
    if user is None:
        return Response(
            {'detail': 'Invalid email or password.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    token, _ = Token.objects.get_or_create(user=user)
    return Response(_payload(user, token))


@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def me(request):
    user = request.user

    if request.method == 'GET':
        token, _ = Token.objects.get_or_create(user=user)
        return Response(_payload(user, token))

    if request.method == 'PATCH':
        # Update the editable profile fields.
        data = request.data
        if 'name' in data:
            user.first_name = data['name']
            user.save()
        profile = user.profile
        if 'phone' in data:
            profile.phone = data['phone']
        if 'address' in data:
            profile.address = data['address']
        profile.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response(_payload(user, token))

    # DELETE: anonymise the customer's past orders (so the accountant keeps
    # accurate financial records), then permanently delete the account.
    from core.models import Order
    Order.objects.filter(customer=user).update(
        customer_name='Anonymised customer',
        address='',
        lat=None,
        lng=None,
    )
    # Deleting the user cascades to their profile and token; the orders survive
    # because the Order.customer FK is on_delete=SET_NULL.
    user.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    """Reset a forgotten password WITHOUT email.

    The user proves ownership by giving their registered email AND the phone
    number on file, then sets a new password. A production system would email
    a secure reset link instead; this no-email version is for the project.

    Body: { email, phone, new_password, new_password2 }
    """
    email = request.data.get('email', '').strip()
    phone = request.data.get('phone', '').strip()
    new_password = request.data.get('new_password', '')
    new_password2 = request.data.get('new_password2', '')

    # Deliberately vague so we don't reveal which accounts exist.
    generic_error = {'detail': 'No account matches that email and phone number.'}

    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        return Response(generic_error, status=status.HTTP_400_BAD_REQUEST)

    profile = getattr(user, 'profile', None)
    on_file = (profile.phone or '').strip() if profile else ''
    # The account must have a phone on file, and it must match — this stops
    # anyone resetting an account that never set a phone number.
    if not on_file or on_file != phone:
        return Response(generic_error, status=status.HTTP_400_BAD_REQUEST)

    if new_password != new_password2:
        return Response(
            {'new_password2': 'The two passwords do not match.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        return Response({'new_password': list(exc.messages)},
                        status=status.HTTP_400_BAD_REQUEST)

    user.set_password(new_password)
    user.save()
    # Log them straight in by returning a fresh token.
    token, _ = Token.objects.get_or_create(user=user)
    return Response(_payload(user, token))


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    """Change the logged-in user's password from the profile page.

    Body: { current_password, new_password, new_password2 }
    Requires the current password (so a stolen token alone can't lock the
    real owner out) and runs the new one through Django's validators.
    """
    user = request.user
    current = request.data.get('current_password', '')
    new_password = request.data.get('new_password', '')
    new_password2 = request.data.get('new_password2', '')

    if not user.check_password(current):
        return Response({'current_password': 'Current password is incorrect.'},
                        status=status.HTTP_400_BAD_REQUEST)
    if new_password != new_password2:
        return Response({'new_password2': 'The two passwords do not match.'},
                        status=status.HTTP_400_BAD_REQUEST)
    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        return Response({'new_password': list(exc.messages)},
                        status=status.HTTP_400_BAD_REQUEST)

    user.set_password(new_password)
    user.save()
    # The DRF token is independent of the password, so the user stays
    # logged in on this device; we return the payload for consistency.
    token, _ = Token.objects.get_or_create(user=user)
    return Response(_payload(user, token))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def loyalty(request):
    """The customer's loyalty balance and full points history."""
    from .models import LoyaltyTransaction
    profile = getattr(request.user, 'profile', None)
    txns = LoyaltyTransaction.objects.filter(user=request.user)[:50]
    return Response({
        'points': profile.loyalty_points if profile else 0,
        'history': [
            {'points': t.points, 'reason': t.reason,
             'created_at': t.created_at.isoformat()}
            for t in txns
        ],
    })
