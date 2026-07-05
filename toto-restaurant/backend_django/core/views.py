"""REST API views.

Each domain model gets a ModelViewSet, which gives full CRUD
(list/create/retrieve/update/delete) via the router in urls.py. The Order
viewset also has custom actions that drive the order lifecycle and call the
C++ Crow service to plan a delivery route.
"""

import datetime
import math
from datetime import timedelta

import requests
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from .models import (
    Category, MenuItem, Driver, Order, Delivery, Review, Payment,
    Ingredient, RecipeItem, Table, Reservation,
)
from .permissions import IsStaffOrReadOnly
from .serializers import (
    CategorySerializer, MenuItemSerializer, DriverSerializer,
    OrderSerializer, DeliverySerializer, ReviewSerializer, PaymentSerializer,
    IngredientSerializer, RecipeItemSerializer, TableSerializer,
    ReservationSerializer,
)


@require_http_methods(["GET"])
def health_backend(request):
    """Liveness probe for the Django backend service."""
    return JsonResponse({
        'status': 'ok',
        'service': 'backend_django',
        'timestamp': datetime.datetime.now().isoformat(),
    })


@require_http_methods(["GET"])
def api_index(request):
    """Friendly landing page at '/' so the bare root isn't a bare 404."""
    return JsonResponse({
        'service': 'Toto backend',
        'endpoints': {
            'admin': '/admin/',
            'health': '/health-backend/',
            'api_root': '/api/',
            'menu_items': '/api/menu-items/',
            'orders': '/api/orders/',
            'drivers': '/api/drivers/',
        },
    })


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsStaffOrReadOnly]


class MenuItemViewSet(viewsets.ModelViewSet):
    permission_classes = [IsStaffOrReadOnly]
    queryset = MenuItem.objects.select_related('category').all()
    serializer_class = MenuItemSerializer


class DriverViewSet(viewsets.ModelViewSet):
    queryset = Driver.objects.all()
    serializer_class = DriverSerializer


class DeliveryViewSet(viewsets.ModelViewSet):
    queryset = Delivery.objects.select_related('order', 'driver').all()
    serializer_class = DeliverySerializer


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer


class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.prefetch_related('items').all()
    serializer_class = OrderSerializer

    def get_queryset(self):
        # Kitchen/delivery screens filter by status; customers use ?mine=1 to
        # see (and live-track) their own orders.
        qs = Order.objects.prefetch_related('items').select_related('delivery', 'delivery__driver')

        # Privacy: the LIST of orders (names, addresses) is staff-only;
        # customers only ever see their own. Detail routes stay reachable by
        # id so a guest who just placed an order can still pay for it.
        if self.action == 'list':
            user = self.request.user
            if not (user.is_authenticated and user.is_staff):
                if user.is_authenticated:
                    qs = qs.filter(customer=user)
                else:
                    return qs.none()

        if self.request.query_params.get('mine') and self.request.user.is_authenticated:
            qs = qs.filter(customer=self.request.user)
        statuses = self.request.query_params.get('status')
        if statuses:
            qs = qs.filter(status__in=[s.strip() for s in statuses.split(',')])
        return qs

    def perform_create(self, serializer):
        # If the request is authenticated, link the order to that customer so
        # it can later be anonymised when they delete their account.
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(customer=user)

    def _require_staff(self, request):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)

    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        """Staff accepts the order and (optionally) sets a prep time."""
        if not self._require_staff(request):
            return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)
        order = self.get_object()
        order.status = Order.Status.CONFIRMED
        prep = request.data.get('prep_minutes')
        if prep is not None:
            order.prep_minutes = int(prep)
        order.save()
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=['post'])
    def prepare(self, request, pk=None):
        """Kitchen (chef) starts preparing the order."""
        if not self._require_staff(request):
            return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)
        order = self.get_object()
        order.status = Order.Status.PREPARING
        order.save()
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """Pay for an order. Cash-on-delivery stays PENDING until delivered;
        card is simulated (a test card ending 0002 is declined). On success the
        customer earns loyalty points (1 per euro, +10 bonus for orders over
        EUR 20) and may redeem points for a discount (100 points = EUR 1)."""
        from decimal import Decimal
        from accounts.models import LoyaltyTransaction

        order = self.get_object()

        # Idempotency guard: a paid order can't be paid again (which would
        # award loyalty points twice).
        existing = Payment.objects.filter(order=order).first()
        if existing and existing.status == Payment.Status.PAID:
            return Response({'detail': 'This order has already been paid.'},
                            status=status.HTTP_400_BAD_REQUEST)

        method = str(request.data.get('method', 'COD')).upper()
        if method not in ('COD', 'CARD'):
            return Response({'detail': 'Invalid payment method.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # Decide success/failure first so we never award or redeem on a decline.
        if method == 'CARD':
            card = str(request.data.get('card_number', '')).replace(' ', '')
            if len(card) < 12:
                return Response({'card_number': 'Enter a valid card number.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if card.endswith('0002'):
                Payment.objects.update_or_create(
                    order=order,
                    defaults={'method': 'CARD', 'status': Payment.Status.FAILED,
                              'amount': order.total},
                )
                return Response({'detail': 'Card declined. Please try another card.'},
                                status=status.HTTP_402_PAYMENT_REQUIRED)
            pay_status = Payment.Status.PAID
        else:
            pay_status = Payment.Status.PENDING

        user = order.customer
        profile = getattr(user, 'profile', None) if user else None

        # Redeem points for a discount (100 points = EUR 1), whole euros only.
        discount = Decimal('0')
        redeem = int(request.data.get('redeem_points') or 0)
        if profile and redeem > 0:
            redeem = (min(redeem, profile.loyalty_points) // 100) * 100
            if redeem > 0:
                discount = min(Decimal(redeem) / 100, order.total)
                profile.loyalty_points -= redeem
                profile.save()
                LoyaltyTransaction.objects.create(
                    user=user, points=-redeem, reason=f'Redeemed on order #{order.id}')

        amount = order.total - discount
        payment, _ = Payment.objects.update_or_create(
            order=order,
            defaults={'method': method, 'status': pay_status, 'amount': amount},
        )

        # Earn points on the order value.
        earned_total = 0
        if profile:
            earned = int(order.total)
            profile.loyalty_points += earned
            LoyaltyTransaction.objects.create(
                user=user, points=earned, reason=f'Order #{order.id}')
            earned_total = earned
            if order.total > 20:
                profile.loyalty_points += 10
                LoyaltyTransaction.objects.create(
                    user=user, points=10, reason='Bonus: order over EUR 20')
                earned_total += 10
            profile.save()

        data = PaymentSerializer(payment).data
        data['points_earned'] = earned_total
        data['points_balance'] = profile.loyalty_points if profile else 0
        return Response(data)

    @action(detail=True, methods=['post'])
    def delivered(self, request, pk=None):
        """Driver marks the order delivered (and collects cash if COD)."""
        if not self._require_staff(request):
            return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)
        order = self.get_object()
        order.status = Order.Status.DELIVERED
        order.save()
        delivery = getattr(order, 'delivery', None)
        if delivery:
            delivery.is_delivered = True
            delivery.save()
        # Cash-on-delivery is collected at the door.
        try:
            payment = order.payment
            if payment.method == 'COD' and payment.status == Payment.Status.PENDING:
                payment.status = Payment.Status.PAID
                payment.save()
        except Exception:
            pass
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=['post'])
    def ready(self, request, pk=None):
        """Kitchen marks the order ready, then we ask the C++ service to plan a
        delivery route for it and record the result as a Delivery."""
        if not self._require_staff(request):
            return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)
        order = self.get_object()
        order.status = Order.Status.READY
        order.save()

        # Gather online drivers with a known position for the optimiser.
        drivers = [
            {'id': d.id, 'lat': d.lat, 'lng': d.lng}
            for d in Driver.objects.filter(is_online=True)
            if d.lat is not None and d.lng is not None
        ]

        payload = {
            # Restaurant location (Eisenbahnstraße 15, 04315 Leipzig, approx).
            'restaurant': {'lat': 51.3459, 'lng': 12.4106},
            'drivers': drivers,
            'orders': [{'id': order.id, 'lat': order.lat, 'lng': order.lng}],
        }

        eta = None
        route = []
        assigned_driver = None
        try:
            resp = requests.post(
                f"{settings.CROW_BACKEND_URL}/optimize-route",
                json=payload, timeout=10,
            )
            if resp.ok:
                data = resp.json()
                assignments = data.get('assignments', [])
                if assignments:
                    first = assignments[0]
                    eta = first.get('eta_minutes')
                    route = first.get('stops', [])
                    driver_id = first.get('driver_id')
                    if driver_id:
                        assigned_driver = Driver.objects.filter(id=driver_id).first()
        except requests.exceptions.RequestException:
            # Crow unavailable — still mark ready, just without an optimised route.
            pass

        delivery, _ = Delivery.objects.update_or_create(
            order=order,
            defaults={'driver': assigned_driver, 'eta_minutes': eta, 'route': route},
        )
        order.status = Order.Status.OUT_FOR_DELIVERY
        order.save()

        return Response({
            'order': self.get_serializer(order).data,
            'delivery': DeliverySerializer(delivery).data,
        }, status=status.HTTP_200_OK)


class IngredientViewSet(viewsets.ModelViewSet):
    """CRUD on the kitchen stockpile. Read is open (the menu page could show
    availability); writing is staff-only."""
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    permission_classes = [IsStaffOrReadOnly]

    @action(detail=True, methods=['post'])
    def adjust(self, request, pk=None):
        """Restock (+) or use up (−) an ingredient: body {"delta": 2.5}."""
        if not (request.user.is_authenticated and request.user.is_staff):
            return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)
        ingredient = self.get_object()
        try:
            delta = float(request.data.get('delta'))
        except (TypeError, ValueError):
            return Response({'delta': 'Provide a number, e.g. {"delta": 2.5}.'},
                            status=status.HTTP_400_BAD_REQUEST)
        ingredient.quantity = max(0.0, ingredient.quantity + delta)
        ingredient.save()
        return Response(self.get_serializer(ingredient).data)


class RecipeItemViewSet(viewsets.ModelViewSet):
    """CRUD on recipe lines — how the virtual kitchen connects dishes to
    ingredients. Staff-only for writes; adding/removing a line immediately
    changes the dish's 'portions possible' and what an order draws down."""
    queryset = RecipeItem.objects.select_related('ingredient', 'menu_item').all()
    serializer_class = RecipeItemSerializer
    permission_classes = [IsStaffOrReadOnly]


class TableViewSet(viewsets.ModelViewSet):
    """Dining-room tables. Customers may read them; managing is staff-only."""
    queryset = Table.objects.all()
    serializer_class = TableSerializer
    permission_classes = [IsStaffOrReadOnly]


@api_view(['GET'])
def kitchen_overview(request):
    """The chefs' virtual kitchen (staff-only).

    Returns the whole stockpile with low-stock flags, plus — for every dish
    that has a recipe — how many portions the current ingredients allow and
    which ingredient runs out first. This is what the kitchen looks at before
    service to decide what to reorder and what to 86.

    A DRF view (not a plain Django view) so the frontend's
    `Authorization: Token …` header is processed.
    """
    if not (request.user.is_authenticated and request.user.is_staff):
        return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)

    ingredients = Ingredient.objects.all()
    ingredients_data = IngredientSerializer(ingredients, many=True).data

    dishes = []
    for item in MenuItem.objects.prefetch_related('recipe__ingredient'):
        recipe = list(item.recipe.all())
        portions = None
        limited_by = None
        if recipe:
            portions = math.inf
            for r in recipe:
                if r.amount <= 0:
                    continue
                can_make = math.floor(r.ingredient.quantity / r.amount)
                if can_make < portions:
                    portions = can_make
                    limited_by = r.ingredient.name
            portions = None if portions is math.inf else portions
        dishes.append({
            'id': item.id,
            'name': item.name,
            'stock': item.stock,                # ready-to-sell portions
            'portions_possible': portions,      # what ingredients allow
            'limited_by': limited_by,           # first ingredient to run out
            'recipe': [
                {'id': r.id, 'ingredient_id': r.ingredient_id,
                 'ingredient': r.ingredient.name, 'amount': r.amount,
                 'unit': r.ingredient.unit}
                for r in recipe
            ],
        })

    return Response({'ingredients': ingredients_data, 'dishes': dishes})


class ReservationViewSet(viewsets.ModelViewSet):
    """Dine-in bookings with a 15-minute hold.

    POST /api/reservations/                {date, time, party_size, guest_name, phone}
    GET  /api/reservations/                customer: own bookings; staff: all
    GET  /api/reservations/availability/   ?date=YYYY-MM-DD&party_size=N
    POST /api/reservations/<id>/confirm/   customer confirms within the hold
    POST /api/reservations/<id>/cancel/
    POST /api/reservations/<id>/seat/      staff marks the party as arrived
    """
    queryset = Reservation.objects.select_related('table').all()
    serializer_class = ReservationSerializer

    # Bookable slots (restaurant hours). Kept server-side so the frontend
    # can't invent times outside opening hours.
    SLOTS = ['12:00', '13:00', '14:00', '17:00', '18:00', '19:00', '20:00', '21:00']

    def _expire_stale_holds(self):
        """Lazy expiry: flip lapsed PENDING holds to EXPIRED. Called before
        any read/booking, which removes the need for a background job."""
        Reservation.objects.filter(
            status=Reservation.Status.PENDING,
            hold_expires_at__lt=timezone.now(),
        ).update(status=Reservation.Status.EXPIRED)

    def get_queryset(self):
        self._expire_stale_holds()
        qs = Reservation.objects.select_related('table').all()
        user = self.request.user
        if not user.is_authenticated:
            return qs.none()
        if not user.is_staff:
            qs = qs.filter(customer=user)
        date = self.request.query_params.get('date')
        if date:
            qs = qs.filter(start_time__date=date)
        return qs

    # --- helpers -----------------------------------------------------------

    def _parse_start(self, date_str, time_str):
        """Combine the picked date + slot into one aware datetime, or None."""
        try:
            naive = datetime.datetime.strptime(
                f'{date_str} {time_str}', '%Y-%m-%d %H:%M')
        except (TypeError, ValueError):
            return None
        return timezone.make_aware(naive, timezone.get_default_timezone())

    def _free_table(self, start, party_size):
        """Smallest active table that fits the party and has no overlapping
        PENDING/CONFIRMED/SEATED booking. All bookings use the default
        duration, so 'overlaps' is: existing start within ±duration of ours."""
        duration = timedelta(minutes=Reservation.DEFAULT_DURATION)
        blocking = [Reservation.Status.PENDING, Reservation.Status.CONFIRMED,
                    Reservation.Status.SEATED]
        candidates = Table.objects.filter(
            is_active=True, seats__gte=party_size).order_by('seats', 'number')
        for table in candidates:
            clash = table.reservations.filter(
                status__in=blocking,
                start_time__gt=start - duration,
                start_time__lt=start + duration,
            ).exists()
            if not clash:
                return table
        return None

    # --- endpoints ---------------------------------------------------------

    def create(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return Response({'detail': 'Please log in to reserve a table.'},
                            status=status.HTTP_401_UNAUTHORIZED)
        self._expire_stale_holds()

        # Validate the party size.
        try:
            party_size = int(request.data.get('party_size', 0))
        except (TypeError, ValueError):
            party_size = 0
        if not 1 <= party_size <= 12:
            return Response({'party_size': 'Party size must be between 1 and 12.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # Validate the slot.
        time_str = str(request.data.get('time', ''))
        if time_str not in self.SLOTS:
            return Response({'time': f'Pick one of the bookable slots: {", ".join(self.SLOTS)}.'},
                            status=status.HTTP_400_BAD_REQUEST)
        start = self._parse_start(request.data.get('date'), time_str)
        if start is None:
            return Response({'date': 'Provide a valid date (YYYY-MM-DD).'},
                            status=status.HTTP_400_BAD_REQUEST)
        if start < timezone.now():
            return Response({'date': 'That time is in the past.'},
                            status=status.HTTP_400_BAD_REQUEST)

        table = self._free_table(start, party_size)
        if table is None:
            return Response(
                {'detail': 'No table is free at that time for your party size. '
                           'Please pick another slot.'},
                status=status.HTTP_400_BAD_REQUEST)

        reservation = Reservation.objects.create(
            table=table,
            customer=request.user,
            guest_name=request.data.get('guest_name') or request.user.first_name
            or request.user.email,
            phone=request.data.get('phone', ''),
            party_size=party_size,
            start_time=start,
            status=Reservation.Status.PENDING,
            hold_expires_at=timezone.now() + timedelta(minutes=Reservation.HOLD_MINUTES),
        )
        return Response(self.get_serializer(reservation).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def availability(self, request):
        """Which slots still have a fitting table on the given date."""
        self._expire_stale_holds()
        date_str = request.query_params.get('date', '')
        try:
            party_size = int(request.query_params.get('party_size', 2))
        except (TypeError, ValueError):
            party_size = 2
        slots = []
        for time_str in self.SLOTS:
            start = self._parse_start(date_str, time_str)
            if start is None:
                return Response({'date': 'Provide a valid date (YYYY-MM-DD).'},
                                status=status.HTTP_400_BAD_REQUEST)
            slots.append({
                'time': time_str,
                'free': start >= timezone.now()
                        and self._free_table(start, party_size) is not None,
            })
        return Response({'date': date_str, 'party_size': party_size, 'slots': slots})

    def _own_or_staff(self, request, reservation):
        return request.user.is_staff or reservation.customer_id == request.user.id

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """Customer confirms within the 15-minute hold window."""
        reservation = self.get_object()
        if not self._own_or_staff(request, reservation):
            return Response({'detail': 'Not your reservation.'},
                            status=status.HTTP_403_FORBIDDEN)
        if reservation.status != Reservation.Status.PENDING:
            return Response({'detail': f'Cannot confirm a {reservation.status.lower()} '
                                       'reservation.'},
                            status=status.HTTP_400_BAD_REQUEST)
        reservation.status = Reservation.Status.CONFIRMED
        reservation.hold_expires_at = None
        reservation.save()
        return Response(self.get_serializer(reservation).data)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        reservation = self.get_object()
        if not self._own_or_staff(request, reservation):
            return Response({'detail': 'Not your reservation.'},
                            status=status.HTTP_403_FORBIDDEN)
        if reservation.status in (Reservation.Status.CANCELLED, Reservation.Status.EXPIRED):
            return Response({'detail': 'Already cancelled or expired.'},
                            status=status.HTTP_400_BAD_REQUEST)
        reservation.status = Reservation.Status.CANCELLED
        reservation.save()
        return Response(self.get_serializer(reservation).data)

    @action(detail=True, methods=['post'])
    def seat(self, request, pk=None):
        """Staff marks the party as arrived and seated."""
        if not (request.user.is_authenticated and request.user.is_staff):
            return Response({'detail': 'Staff only.'}, status=status.HTTP_403_FORBIDDEN)
        reservation = self.get_object()
        if reservation.status not in (Reservation.Status.PENDING,
                                      Reservation.Status.CONFIRMED):
            return Response({'detail': f'Cannot seat a {reservation.status.lower()} '
                                       'reservation.'},
                            status=status.HTTP_400_BAD_REQUEST)
        reservation.status = Reservation.Status.SEATED
        reservation.hold_expires_at = None
        reservation.save()
        return Response(self.get_serializer(reservation).data)
