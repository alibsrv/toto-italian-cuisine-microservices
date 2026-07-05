"""
Domain models for Toto Italian Cuisine (a single-restaurant ordering platform).

These map directly to the class diagram you'll draw for the report: Category and
MenuItem describe what's for sale; Order + OrderItem capture a customer's order;
Driver + Delivery cover the logistics the C++ service optimises; Review closes
the loop after delivery.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models


class Category(models.Model):
    """A menu section, e.g. Pizza, Pasta, Drinks."""
    name = models.CharField(max_length=80, unique=True)

    class Meta:
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    """A single dish or drink Toto sells."""
    category = models.ForeignKey(
        Category, related_name='items', null=True, blank=True,
        on_delete=models.SET_NULL,
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    # Comma-separated ingredients a customer may choose to exclude.
    ingredients = models.CharField(max_length=255, blank=True)
    price = models.DecimalField(max_digits=7, decimal_places=2)
    is_available = models.BooleanField(default=True)
    image_url = models.URLField(blank=True)
    # Stockpile: how many portions are available. Placing an order decrements
    # this; when it hits 0 the item can't be ordered.
    stock = models.PositiveIntegerField(default=50)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} (€{self.price})'


class Driver(models.Model):
    """One of Toto's delivery drivers."""
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=40, blank=True)
    is_online = models.BooleanField(default=True)
    # Current position, used by the C++ route optimiser.
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)

    def __str__(self):
        return self.name


class Order(models.Model):
    """A customer's order and its lifecycle state."""

    class Status(models.TextChoices):
        PLACED = 'PLACED', 'Placed'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        PREPARING = 'PREPARING', 'Preparing'
        READY = 'READY', 'Ready'
        OUT_FOR_DELIVERY = 'OUT_FOR_DELIVERY', 'Out for delivery'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    # Link to the registered customer, if any. SET_NULL means deleting the
    # user keeps the order (with its financial totals) for the accountant —
    # we just anonymise the personal fields below.
    customer = models.ForeignKey(
        User, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='orders',
    )
    customer_name = models.CharField(max_length=120)
    address = models.CharField(max_length=255, blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PLACED,
    )
    prep_minutes = models.PositiveIntegerField(default=20)
    note = models.CharField(max_length=255, blank=True)

    # Money is computed server-side from the menu when the order is created.
    subtotal = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=9, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Order #{self.pk} — {self.customer_name} ({self.status})'

    def recompute_totals(self, delivery_fee=None):
        """Recalculate subtotal/total from the current line items."""
        self.subtotal = sum(
            (item.unit_price * item.qty for item in self.items.all()),
            start=0,
        )
        if delivery_fee is not None:
            self.delivery_fee = delivery_fee
        self.total = self.subtotal + self.delivery_fee


class OrderItem(models.Model):
    """A single line on an order. Price/name are snapshotted at order time so
    later menu edits don't rewrite past orders."""
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    menu_item = models.ForeignKey(
        MenuItem, null=True, blank=True, on_delete=models.SET_NULL,
    )
    name_snapshot = models.CharField(max_length=120)
    unit_price = models.DecimalField(max_digits=7, decimal_places=2)
    qty = models.PositiveIntegerField(default=1)
    note = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f'{self.qty} x {self.name_snapshot}'


class Delivery(models.Model):
    """The delivery job for an order, including the route the C++ service plans."""
    order = models.OneToOneField(Order, related_name='delivery', on_delete=models.CASCADE)
    driver = models.ForeignKey(
        Driver, null=True, blank=True, related_name='deliveries', on_delete=models.SET_NULL,
    )
    eta_minutes = models.PositiveIntegerField(null=True, blank=True)
    # Ordered list of stop coordinates returned by the optimiser (stored as JSON).
    route = models.JSONField(default=list, blank=True)
    is_delivered = models.BooleanField(default=False)

    def __str__(self):
        return f'Delivery for order #{self.order_id}'


class Review(models.Model):
    """Customer rating of the food and the delivery after an order completes."""
    order = models.ForeignKey(Order, related_name='reviews', on_delete=models.CASCADE)
    food_rating = models.PositiveSmallIntegerField(default=5)
    delivery_rating = models.PositiveSmallIntegerField(default=5)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Review for order #{self.order_id}'


class Payment(models.Model):
    """A payment for an order. Card payments are simulated (no real money):
    a test card ending in 0002 is declined, anything else is approved."""

    class Method(models.TextChoices):
        COD = 'COD', 'Cash on delivery'
        CARD = 'CARD', 'Card'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        FAILED = 'FAILED', 'Failed'

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    method = models.CharField(max_length=8, choices=Method.choices, default=Method.COD)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Payment for order #{self.order_id} ({self.status})'


class Ingredient(models.Model):
    """A raw product in the kitchen stockpile (flour, mozzarella, ...).

    This is different from MenuItem.stock (ready-to-sell portions of a dish):
    ingredients are what the chefs cook FROM. The 'virtual kitchen' page shows
    these levels so the chefs know what to reorder before service.
    """
    name = models.CharField(max_length=80, unique=True)
    unit = models.CharField(max_length=20, default='pcs')  # kg, L, pcs, bunch…
    quantity = models.FloatField(default=0)
    # When quantity falls to or below this, the kitchen page flags it "low".
    low_stock_threshold = models.FloatField(default=1)

    class Meta:
        ordering = ['name']

    @property
    def is_low(self):
        return self.quantity <= self.low_stock_threshold

    def __str__(self):
        return f'{self.name}: {self.quantity} {self.unit}'


class RecipeItem(models.Model):
    """How much of one ingredient a single portion of a dish uses.

    A MenuItem's recipe is the set of its RecipeItems. When an order is
    placed, each line item draws its recipe amounts down from the stockpile,
    so the virtual kitchen always reflects what's really left.
    """
    menu_item = models.ForeignKey(MenuItem, related_name='recipe', on_delete=models.CASCADE)
    ingredient = models.ForeignKey(Ingredient, related_name='used_in', on_delete=models.CASCADE)
    amount = models.FloatField(default=0)  # per portion, in the ingredient's unit

    class Meta:
        unique_together = [('menu_item', 'ingredient')]

    def __str__(self):
        return f'{self.menu_item.name}: {self.amount} {self.ingredient.unit} {self.ingredient.name}'


class Table(models.Model):
    """A physical table in the restaurant, used for dine-in reservations."""
    number = models.PositiveIntegerField(unique=True)
    seats = models.PositiveIntegerField(default=2)
    is_active = models.BooleanField(default=True)  # set False to take a table offline

    class Meta:
        ordering = ['number']

    def __str__(self):
        return f'Table {self.number} ({self.seats} seats)'


class Reservation(models.Model):
    """A dine-in booking.

    Lifecycle: booking creates a PENDING hold that keeps the table for
    HOLD_MINUTES; the customer must confirm within that window or the hold
    lapses to EXPIRED (checked lazily whenever reservations are read — no
    background scheduler needed). Staff mark the party SEATED on arrival.
    """

    HOLD_MINUTES = 15          # how long an unconfirmed booking keeps the table
    DEFAULT_DURATION = 90      # minutes a party occupies the table

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending (held)'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        SEATED = 'SEATED', 'Seated'
        CANCELLED = 'CANCELLED', 'Cancelled'
        EXPIRED = 'EXPIRED', 'Expired'

    table = models.ForeignKey(Table, related_name='reservations', on_delete=models.CASCADE)
    # SET_NULL so deleting an account keeps the (anonymised) booking history.
    customer = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='reservations',
    )
    guest_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=40, blank=True)
    party_size = models.PositiveIntegerField(default=2)
    start_time = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(default=DEFAULT_DURATION)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_time']

    @property
    def end_time(self):
        return self.start_time + timedelta(minutes=self.duration_minutes)

    def __str__(self):
        return (f'Reservation for {self.guest_name} — table {self.table.number}, '
                f'{self.start_time:%Y-%m-%d %H:%M} ({self.status})')
