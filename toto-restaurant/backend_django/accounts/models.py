"""
Customer accounts.

Django's built-in User already stores name, email, and a securely hashed
password. A customer also needs a phone number and a delivery address, so we
attach those in a CustomerProfile linked one-to-one to the User. This matches
the "comprehensive profile" in the Discovery & Profile Creation scenario.
"""

from django.contrib.auth.models import User
from django.db import models


class CustomerProfile(models.Model):
    class Role(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        MANAGER = 'manager', 'Manager'
        CHEF = 'chef', 'Chef'
        DRIVER = 'driver', 'Driver'

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='profile',
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=255, blank=True)
    loyalty_points = models.PositiveIntegerField(default=0)
    # Optional coordinates for the delivery address (used later by routing).
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f'Profile: {self.user.email or self.user.username} ({self.role})'


class LoyaltyTransaction(models.Model):
    """A single change to a customer's loyalty points — earning or redeeming.
    The full list is the customer's 'bonus history'."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='loyalty')
    points = models.IntegerField()  # positive = earned, negative = redeemed
    reason = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.email}: {self.points:+d} ({self.reason})'
