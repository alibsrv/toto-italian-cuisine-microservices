"""Tests for the account scenarios: registration (with password confirmation),
login, profile update, and delete-with-anonymisation.
Run with: python manage.py test accounts
"""

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from core.models import MenuItem, Order
from .models import CustomerProfile


class RegisterTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.valid = {
            'name': 'Mario Rossi',
            'email': 'mario@example.com',
            'password': 'Str0ng-Passw0rd',
            'password2': 'Str0ng-Passw0rd',
            'phone': '+49 151 1234567',
            'address': 'Eisenbahnstrasse 15, Leipzig',
        }

    def test_register_success(self):
        resp = self.client.post('/api/auth/register/', self.valid, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertIn('token', resp.json())
        self.assertEqual(CustomerProfile.objects.count(), 1)

    def test_register_rejects_duplicate_email(self):
        self.client.post('/api/auth/register/', self.valid, format='json')
        resp = self.client.post('/api/auth/register/', self.valid, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('email', resp.json())

    def test_register_rejects_weak_password(self):
        data = dict(self.valid, password='123', password2='123')
        resp = self.client.post('/api/auth/register/', data, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('password', resp.json())

    def test_register_rejects_password_mismatch(self):
        data = dict(self.valid, password2='Different-Passw0rd')
        resp = self.client.post('/api/auth/register/', data, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('password2', resp.json())


class ProfileTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        resp = self.client.post('/api/auth/register/', {
            'name': 'Luigi', 'email': 'luigi@example.com',
            'password': 'Str0ng-Passw0rd', 'password2': 'Str0ng-Passw0rd',
        }, format='json')
        self.token = resp.json()['token']
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token)

    def test_update_profile(self):
        resp = self.client.patch('/api/auth/me/', {
            'name': 'Luigi Verdi', 'phone': '+49 000', 'address': 'New Street 1',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body['user']['name'], 'Luigi Verdi')
        self.assertEqual(body['user']['phone'], '+49 000')
        self.assertEqual(body['user']['address'], 'New Street 1')

    def test_delete_account_anonymises_orders(self):
        pizza = MenuItem.objects.create(name='Margherita', price=Decimal('9.50'))
        order_resp = self.client.post('/api/orders/', {
            'customer_name': 'Luigi', 'address': 'Old Street 2',
            'delivery_fee': '2.50',
            'items': [{'menu_item': pizza.id, 'qty': 2}],
        }, format='json')
        self.assertEqual(order_resp.status_code, 201, order_resp.content)
        order_id = order_resp.json()['id']

        resp = self.client.delete('/api/auth/me/')
        self.assertEqual(resp.status_code, 204)

        self.assertFalse(User.objects.filter(email='luigi@example.com').exists())
        order = Order.objects.get(id=order_id)
        self.assertIsNone(order.customer)
        self.assertEqual(order.customer_name, 'Anonymised customer')
        self.assertEqual(order.address, '')
        self.assertEqual(order.total, Decimal('21.50'))


class LoginTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.post('/api/auth/register/', {
            'name': 'Peach', 'email': 'peach@example.com',
            'password': 'Str0ng-Passw0rd', 'password2': 'Str0ng-Passw0rd',
        }, format='json')

    def test_login_success(self):
        resp = self.client.post('/api/auth/login/', {
            'email': 'peach@example.com', 'password': 'Str0ng-Passw0rd',
        }, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('token', resp.json())

    def test_login_wrong_password(self):
        resp = self.client.post('/api/auth/login/', {
            'email': 'peach@example.com', 'password': 'wrong',
        }, format='json')
        self.assertEqual(resp.status_code, 401)

    def test_staff_account_can_login_with_email(self):
        """Seeded staff have a short username (e.g. 'chef') but log in on the
        frontend with their email — the login view falls back to an email
        lookup for exactly this case."""
        staff = User.objects.create_user('chef', 'chef@toto.local', 'chef1234')
        staff.is_staff = True
        staff.save()
        resp = self.client.post('/api/auth/login/', {
            'email': 'chef@toto.local', 'password': 'chef1234',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.json()['user']['is_staff'])


class ChangePasswordTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        resp = self.client.post('/api/auth/register/', {
            'name': 'Yoshi', 'email': 'yoshi@example.com',
            'password': 'Str0ng-Passw0rd', 'password2': 'Str0ng-Passw0rd',
        }, format='json')
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + resp.json()['token'])

    def test_change_password_success(self):
        resp = self.client.post('/api/auth/change-password/', {
            'current_password': 'Str0ng-Passw0rd',
            'new_password': 'Even-Str0nger-1', 'new_password2': 'Even-Str0nger-1',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        login = APIClient().post('/api/auth/login/', {
            'email': 'yoshi@example.com', 'password': 'Even-Str0nger-1'}, format='json')
        self.assertEqual(login.status_code, 200)

    def test_change_password_wrong_current(self):
        resp = self.client.post('/api/auth/change-password/', {
            'current_password': 'wrong',
            'new_password': 'Even-Str0nger-1', 'new_password2': 'Even-Str0nger-1',
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('current_password', resp.json())

    def test_change_password_mismatch(self):
        resp = self.client.post('/api/auth/change-password/', {
            'current_password': 'Str0ng-Passw0rd',
            'new_password': 'Even-Str0nger-1', 'new_password2': 'different',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_change_password_requires_login(self):
        resp = APIClient().post('/api/auth/change-password/', {
            'current_password': 'x', 'new_password': 'y', 'new_password2': 'y',
        }, format='json')
        self.assertEqual(resp.status_code, 401)


class ResetPasswordTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.post('/api/auth/register/', {
            'name': 'Toad', 'email': 'toad@example.com',
            'password': 'Str0ng-Passw0rd', 'password2': 'Str0ng-Passw0rd',
            'phone': '+49 151 999',
        }, format='json')

    def test_reset_success_then_login_with_new_password(self):
        resp = self.client.post('/api/auth/reset-password/', {
            'email': 'toad@example.com', 'phone': '+49 151 999',
            'new_password': 'Br4nd-New-Pass', 'new_password2': 'Br4nd-New-Pass',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        # Old password no longer works, new one does.
        old = self.client.post('/api/auth/login/', {
            'email': 'toad@example.com', 'password': 'Str0ng-Passw0rd'}, format='json')
        self.assertEqual(old.status_code, 401)
        new = self.client.post('/api/auth/login/', {
            'email': 'toad@example.com', 'password': 'Br4nd-New-Pass'}, format='json')
        self.assertEqual(new.status_code, 200)

    def test_reset_rejects_wrong_phone(self):
        resp = self.client.post('/api/auth/reset-password/', {
            'email': 'toad@example.com', 'phone': 'wrong-number',
            'new_password': 'Br4nd-New-Pass', 'new_password2': 'Br4nd-New-Pass',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_reset_rejects_password_mismatch(self):
        resp = self.client.post('/api/auth/reset-password/', {
            'email': 'toad@example.com', 'phone': '+49 151 999',
            'new_password': 'Br4nd-New-Pass', 'new_password2': 'different',
        }, format='json')
        self.assertEqual(resp.status_code, 400)
