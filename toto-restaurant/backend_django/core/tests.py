"""Unit tests for the core features: menu permissions, stockpile, and the
kitchen/delivery lifecycle. Run with: python manage.py test"""

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Category, MenuItem, Order


def staff_client():
    user = User.objects.create_user('mgr', 'mgr@x.com', 'pass12345')
    user.is_staff = True
    user.save()
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def customer_client():
    user = User.objects.create_user('cust', 'cust@x.com', 'pass12345')  # not staff
    c = APIClient()
    c.force_authenticate(user=user)
    return c


class MenuPermissionTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Pizza')

    def test_customer_cannot_create_menu_item(self):
        resp = customer_client().post('/api/menu-items/',
                                      {'name': 'X', 'price': '5.00'}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_customer_cannot_delete_menu_item(self):
        item = MenuItem.objects.create(name='Margherita', price=Decimal('9.50'))
        resp = customer_client().delete(f'/api/menu-items/{item.id}/')
        self.assertEqual(resp.status_code, 403)

    def test_staff_can_create_menu_item(self):
        resp = staff_client().post('/api/menu-items/', {
            'name': 'Margherita', 'price': '9.50', 'category': self.category.id,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)

    def test_anyone_can_read_menu(self):
        MenuItem.objects.create(name='Margherita', price=Decimal('9.50'))
        resp = APIClient().get('/api/menu-items/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 1)


class OrderStockTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.pizza = MenuItem.objects.create(name='Margherita', price=Decimal('9.50'), stock=10)
        self.drink = MenuItem.objects.create(name='Cola', price=Decimal('2.50'), stock=10)

    def test_order_totals_and_stock_decrement(self):
        resp = self.client.post('/api/orders/', {
            'customer_name': 'Mario', 'delivery_fee': '2.50',
            'items': [
                {'menu_item': self.pizza.id, 'qty': 2},
                {'menu_item': self.drink.id, 'qty': 1},
            ],
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(Decimal(resp.json()['total']), Decimal('24.00'))
        self.pizza.refresh_from_db()
        self.drink.refresh_from_db()
        self.assertEqual(self.pizza.stock, 8)
        self.assertEqual(self.drink.stock, 9)

    def test_order_rejected_when_out_of_stock(self):
        rare = MenuItem.objects.create(name='Rare dish', price=Decimal('5.00'), stock=1)
        resp = self.client.post('/api/orders/', {
            'customer_name': 'Mario',
            'items': [{'menu_item': rare.id, 'qty': 3}],
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        rare.refresh_from_db()
        self.assertEqual(rare.stock, 1)  # unchanged


class KitchenDeliveryTests(TestCase):
    def test_accept_requires_staff(self):
        order = Order.objects.create(customer_name='Luigi')
        resp = APIClient().post(f'/api/orders/{order.id}/accept/', {}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_staff_lifecycle(self):
        c = staff_client()
        order = Order.objects.create(customer_name='Luigi')
        r1 = c.post(f'/api/orders/{order.id}/accept/', {'prep_minutes': 25}, format='json')
        self.assertEqual(r1.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)

        r2 = c.post(f'/api/orders/{order.id}/prepare/')
        self.assertEqual(r2.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PREPARING)

        r3 = c.post(f'/api/orders/{order.id}/delivered/')
        self.assertEqual(r3.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DELIVERED)


class PaymentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.pizza = MenuItem.objects.create(name='Margherita', price=Decimal('9.50'), stock=10)
        r = self.client.post('/api/orders/', {
            'customer_name': 'Mario', 'delivery_fee': '2.50',
            'items': [{'menu_item': self.pizza.id, 'qty': 1}],
        }, format='json')
        self.order_id = r.json()['id']

    def test_cash_on_delivery_is_pending(self):
        r = self.client.post(f'/api/orders/{self.order_id}/pay/',
                             {'method': 'COD'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['status'], 'PENDING')

    def test_card_success(self):
        r = self.client.post(f'/api/orders/{self.order_id}/pay/',
                             {'method': 'CARD', 'card_number': '4111111111111111'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['status'], 'PAID')

    def test_card_declined(self):
        r = self.client.post(f'/api/orders/{self.order_id}/pay/',
                             {'method': 'CARD', 'card_number': '4000000000000002'}, format='json')
        self.assertEqual(r.status_code, 402)


class LoyaltyAndExclusionTests(TestCase):
    def setUp(self):
        from accounts.models import CustomerProfile
        self.user = User.objects.create_user('cust2', 'cust2@x.com', 'pass12345')
        CustomerProfile.objects.create(user=self.user, role='customer')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.dish = MenuItem.objects.create(name='Big', price=Decimal('10.50'), stock=50)

    def _points(self):
        from accounts.models import CustomerProfile
        return CustomerProfile.objects.get(user=self.user).loyalty_points

    def _place(self, qty):
        r = self.client.post('/api/orders/', {
            'customer_name': 'C', 'delivery_fee': '2.50',
            'items': [{'menu_item': self.dish.id, 'qty': qty}],
        }, format='json')
        return r.json()['id'], Decimal(r.json()['total'])

    def test_earn_points_with_bonus_over_20(self):
        oid, total = self._place(3)  # 3*10.50 + 2.50 = 34.00 (> 20 -> +10 bonus)
        r = self.client.post(f'/api/orders/{oid}/pay/', {'method': 'COD'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['points_earned'], int(total) + 10)
        self.assertEqual(self._points(), int(total) + 10)

    def test_no_bonus_under_20(self):
        oid, total = self._place(1)  # 13.00 (< 20 -> no bonus)
        r = self.client.post(f'/api/orders/{oid}/pay/', {'method': 'COD'}, format='json')
        self.assertEqual(r.json()['points_earned'], int(total))

    def test_redeem_points_for_discount(self):
        from accounts.models import CustomerProfile
        p = CustomerProfile.objects.get(user=self.user)
        p.loyalty_points = 300
        p.save()
        oid, total = self._place(1)  # 13.00
        r = self.client.post(f'/api/orders/{oid}/pay/', {
            'method': 'CARD', 'card_number': '4111111111111111', 'redeem_points': 200,
        }, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        # 200 redeemed (EUR 2 off), then earned int(13.00)=13 -> 300-200+13 = 113
        self.assertEqual(self._points(), 300 - 200 + int(total))
        # amount charged = total - 2.00
        self.assertEqual(Decimal(r.json()['amount']), total - Decimal('2.00'))

    def test_ingredient_exclusion_saved_as_note(self):
        from core.models import OrderItem
        r = self.client.post('/api/orders/', {
            'customer_name': 'C',
            'items': [{'menu_item': self.dish.id, 'qty': 1, 'note': 'No onions, No garlic'}],
        }, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(OrderItem.objects.first().note, 'No onions, No garlic')

    def test_mine_filter_returns_only_my_orders(self):
        self._place(1)  # mine
        other = User.objects.create_user('other', 'o@x.com', 'pass12345')
        Order.objects.create(customer=other, customer_name='Other')
        resp = self.client.get('/api/orders/?mine=1')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(all(o['customer_name'] == 'C' for o in resp.json()))

    def test_anonymous_cannot_list_orders(self):
        """Privacy: the order list (names, addresses) is not public."""
        self._place(1)
        resp = APIClient().get('/api/orders/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), [])

    def test_paying_twice_is_rejected(self):
        """The idempotency guard stops double payment (and double points)."""
        oid, _ = self._place(1)
        first = self.client.post(f'/api/orders/{oid}/pay/', {
            'method': 'CARD', 'card_number': '4111111111111111'}, format='json')
        self.assertEqual(first.status_code, 200, first.content)
        points_after_first = self._points()
        second = self.client.post(f'/api/orders/{oid}/pay/', {
            'method': 'CARD', 'card_number': '4111111111111111'}, format='json')
        self.assertEqual(second.status_code, 400)
        self.assertEqual(self._points(), points_after_first)  # unchanged


class ReservationTests(TestCase):
    """Dine-in bookings: the 15-minute hold, double-booking, and confirm."""

    def setUp(self):
        from core.models import Table
        Table.objects.create(number=1, seats=2)
        Table.objects.create(number=2, seats=4)
        self.user = User.objects.create_user('diner', 'diner@x.com', 'pass12345')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        # A future date so 'in the past' validation never trips.
        self.booking = {'date': '2030-06-01', 'time': '18:00',
                        'party_size': 2, 'guest_name': 'Mario', 'phone': '0151'}

    def test_reservation_requires_login(self):
        resp = APIClient().post('/api/reservations/', self.booking, format='json')
        self.assertEqual(resp.status_code, 401)

    def test_booking_creates_pending_hold(self):
        resp = self.client.post('/api/reservations/', self.booking, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(body['status'], 'PENDING')
        # The hold is about 15 minutes (>14 min left right after booking).
        self.assertGreater(body['seconds_left'], 14 * 60)
        # The smallest fitting table (2 seats) was chosen for a party of 2.
        self.assertEqual(body['seats'], 2)

    def test_no_double_booking_same_table(self):
        # Two parties of 3 both need the single 4-seat table at the same time.
        big = dict(self.booking, party_size=3)
        first = self.client.post('/api/reservations/', big, format='json')
        self.assertEqual(first.status_code, 201, first.content)
        second = self.client.post('/api/reservations/', big, format='json')
        self.assertEqual(second.status_code, 400)
        self.assertIn('No table is free', second.json()['detail'])

    def test_confirm_within_hold(self):
        created = self.client.post('/api/reservations/', self.booking, format='json').json()
        resp = self.client.post(f"/api/reservations/{created['id']}/confirm/")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'CONFIRMED')

    def test_lapsed_hold_expires_and_frees_the_table(self):
        from django.utils import timezone
        from datetime import timedelta
        from core.models import Reservation
        created = self.client.post('/api/reservations/', self.booking, format='json').json()
        # Simulate the 15 minutes passing without confirmation.
        Reservation.objects.filter(id=created['id']).update(
            hold_expires_at=timezone.now() - timedelta(minutes=1))
        listing = self.client.get('/api/reservations/')  # triggers lazy expiry
        statuses = {r['id']: r['status'] for r in listing.json()}
        self.assertEqual(statuses[created['id']], 'EXPIRED')
        # The slot is bookable again.
        again = self.client.post('/api/reservations/', self.booking, format='json')
        self.assertEqual(again.status_code, 201, again.content)

    def test_invalid_slot_rejected(self):
        resp = self.client.post('/api/reservations/',
                                dict(self.booking, time='03:00'), format='json')
        self.assertEqual(resp.status_code, 400)


class VirtualKitchenTests(TestCase):
    """The ingredient stockpile and the chefs' kitchen overview."""

    def setUp(self):
        from core.models import Ingredient, RecipeItem
        self.dough = Ingredient.objects.create(
            name='Pizza dough', unit='pcs', quantity=10, low_stock_threshold=2)
        self.cheese = Ingredient.objects.create(
            name='Mozzarella', unit='kg', quantity=1.0, low_stock_threshold=0.5)
        self.pizza = MenuItem.objects.create(
            name='Margherita', price=Decimal('9.50'), stock=50)
        RecipeItem.objects.create(menu_item=self.pizza, ingredient=self.dough, amount=1)
        RecipeItem.objects.create(menu_item=self.pizza, ingredient=self.cheese, amount=0.2)

    def test_order_draws_down_ingredients(self):
        resp = APIClient().post('/api/orders/', {
            'customer_name': 'Mario',
            'items': [{'menu_item': self.pizza.id, 'qty': 2}],
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.dough.refresh_from_db()
        self.cheese.refresh_from_db()
        self.assertEqual(self.dough.quantity, 8)          # 10 − 2×1
        self.assertAlmostEqual(self.cheese.quantity, 0.6)  # 1.0 − 2×0.2

    def test_kitchen_overview_reports_cookable_portions(self):
        resp = staff_client().get('/api/kitchen/overview/')
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        dish = next(d for d in data['dishes'] if d['id'] == self.pizza.id)
        # dough allows 10 portions, cheese allows floor(1.0/0.2)=5 → cheese limits.
        self.assertEqual(dish['portions_possible'], 5)
        self.assertEqual(dish['limited_by'], 'Mozzarella')

    def test_kitchen_overview_is_staff_only(self):
        resp = customer_client().get('/api/kitchen/overview/')
        self.assertEqual(resp.status_code, 403)

    def test_staff_can_restock(self):
        resp = staff_client().post(f'/api/ingredients/{self.cheese.id}/adjust/',
                                   {'delta': 2.5}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.cheese.refresh_from_db()
        self.assertAlmostEqual(self.cheese.quantity, 3.5)

    def test_customer_cannot_restock(self):
        resp = customer_client().post(f'/api/ingredients/{self.cheese.id}/adjust/',
                                      {'delta': 2.5}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_staff_can_edit_recipes_and_portions_update(self):
        """Connecting a new ingredient to a dish immediately changes how many
        portions the kitchen overview says it can cook."""
        from core.models import Ingredient
        basil = Ingredient.objects.create(
            name='Basil', unit='bunch', quantity=1, low_stock_threshold=1)
        client = staff_client()
        resp = client.post('/api/recipe-items/', {
            'menu_item': self.pizza.id, 'ingredient': basil.id, 'amount': 0.5,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        overview = client.get('/api/kitchen/overview/').json()
        dish = next(d for d in overview['dishes'] if d['id'] == self.pizza.id)
        # basil allows floor(1/0.5)=2 portions — now the tightest constraint.
        self.assertEqual(dish['portions_possible'], 2)
        self.assertEqual(dish['limited_by'], 'Basil')
        # Disconnecting it restores the cheese limit (5 portions).
        line_id = resp.json()['id']
        del_resp = client.delete(f'/api/recipe-items/{line_id}/')
        self.assertEqual(del_resp.status_code, 204)
        overview = client.get('/api/kitchen/overview/').json()
        dish = next(d for d in overview['dishes'] if d['id'] == self.pizza.id)
        self.assertEqual(dish['portions_possible'], 5)

    def test_customer_cannot_edit_recipes(self):
        resp = customer_client().post('/api/recipe-items/', {
            'menu_item': self.pizza.id, 'ingredient': self.dough.id, 'amount': 1,
        }, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_recipe_rejects_non_positive_amount(self):
        from core.models import Ingredient
        salt = Ingredient.objects.create(name='Salt', unit='kg', quantity=5)
        resp = staff_client().post('/api/recipe-items/', {
            'menu_item': self.pizza.id, 'ingredient': salt.id, 'amount': 0,
        }, format='json')
        self.assertEqual(resp.status_code, 400)
