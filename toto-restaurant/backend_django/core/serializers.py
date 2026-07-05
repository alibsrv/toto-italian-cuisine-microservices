"""DRF serializers. The OrderSerializer accepts nested line items on create and
snapshots each item's name/price from the live menu."""

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import (
    Category, MenuItem, Driver, Order, OrderItem, Delivery, Review, Payment,
    Ingredient, RecipeItem, Table, Reservation,
)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name']


class MenuItemSerializer(serializers.ModelSerializer):
    # Expose the category name too, read-only, so the frontend can show it
    # without a second request.
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'name', 'description', 'price', 'is_available',
            'image_url', 'category', 'category_name', 'stock', 'ingredients',
        ]


class DriverSerializer(serializers.ModelSerializer):
    class Meta:
        model = Driver
        fields = ['id', 'name', 'phone', 'is_online', 'lat', 'lng']


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ['id', 'menu_item', 'name_snapshot', 'unit_price', 'qty', 'note']
        # These are filled in server-side from the menu on create.
        read_only_fields = ['name_snapshot', 'unit_price']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)
    delivery_info = serializers.SerializerMethodField()
    payment_info = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'customer_name', 'address', 'lat', 'lng', 'status',
            'prep_minutes', 'note', 'subtotal', 'delivery_fee', 'total',
            'created_at', 'items', 'delivery_info', 'payment_info',
        ]
        read_only_fields = ['subtotal', 'total', 'created_at']

    def get_payment_info(self, obj):
        try:
            p = obj.payment
        except Exception:
            return None
        return {'method': p.method, 'status': p.status, 'amount': str(p.amount)}

    def get_delivery_info(self, obj):
        try:
            d = obj.delivery
        except Exception:
            return None
        return {
            'driver_name': d.driver.name if d.driver else None,
            'eta_minutes': d.eta_minutes,
            'is_delivered': d.is_delivered,
        }

    @transaction.atomic
    def create(self, validated_data):
        """Create the order and its line items in one call, snapshotting each
        item's current name and price, and drawing down the stockpile.

        Runs inside a transaction so a failure halfway (e.g. one line out of
        stock) can never leave a half-written order or half-decremented stock.
        """
        items_data = validated_data.pop('items', [])
        delivery_fee = validated_data.get('delivery_fee', 0)

        # Stock check first — refuse the whole order if anything is short.
        for item in items_data:
            menu_item = item['menu_item']
            qty = item.get('qty', 1)
            if menu_item.stock < qty:
                raise serializers.ValidationError(
                    f"Not enough '{menu_item.name}' in stock "
                    f"(have {menu_item.stock}, need {qty})."
                )

        order = Order.objects.create(**validated_data)

        for item in items_data:
            menu_item = item['menu_item']
            qty = item.get('qty', 1)
            OrderItem.objects.create(
                order=order,
                menu_item=menu_item,
                name_snapshot=menu_item.name,
                unit_price=menu_item.price,
                qty=qty,
                note=item.get('note', ''),
            )
            # Draw down the ready-portion stockpile.
            menu_item.stock -= qty
            if menu_item.stock == 0:
                menu_item.is_available = False
            menu_item.save()

            # Also draw the dish's recipe amounts from the ingredient
            # stockpile, so the chefs' virtual kitchen reflects reality.
            # Floor at 0 — a missing recipe or generous portioning must not
            # block a sale; MenuItem.stock is the hard gate.
            for recipe_item in menu_item.recipe.select_related('ingredient'):
                ingredient = recipe_item.ingredient
                ingredient.quantity = max(
                    0.0, ingredient.quantity - recipe_item.amount * qty)
                ingredient.save()

        order.recompute_totals(delivery_fee=delivery_fee)
        order.save()
        return order


class DeliverySerializer(serializers.ModelSerializer):
    driver_name = serializers.CharField(source='driver.name', read_only=True)

    class Meta:
        model = Delivery
        fields = [
            'id', 'order', 'driver', 'driver_name', 'eta_minutes',
            'route', 'is_delivered',
        ]


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ['id', 'order', 'food_rating', 'delivery_rating', 'comment', 'created_at']
        read_only_fields = ['created_at']


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ['id', 'order', 'method', 'status', 'amount', 'created_at']
        read_only_fields = ['status', 'amount', 'created_at']


class IngredientSerializer(serializers.ModelSerializer):
    # Computed flag so the frontend doesn't re-implement the threshold rule.
    is_low = serializers.BooleanField(read_only=True)

    class Meta:
        model = Ingredient
        fields = ['id', 'name', 'unit', 'quantity', 'low_stock_threshold', 'is_low']


class RecipeItemSerializer(serializers.ModelSerializer):
    """One line of a dish's recipe. Editable from the virtual kitchen, so the
    chefs can connect any ingredient to any dish (shared ingredients — dough,
    mozzarella — naturally link many dishes to the same stock)."""

    ingredient_name = serializers.CharField(source='ingredient.name', read_only=True)
    unit = serializers.CharField(source='ingredient.unit', read_only=True)

    class Meta:
        model = RecipeItem
        fields = ['id', 'menu_item', 'ingredient', 'ingredient_name', 'unit', 'amount']

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError('Amount per portion must be positive.')
        return value


class TableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Table
        fields = ['id', 'number', 'seats', 'is_active']


class ReservationSerializer(serializers.ModelSerializer):
    """Read-side serializer for reservations. Creation is handled in the
    viewset (it needs table-finding logic), so every field here is read-only
    except none — this only ever renders."""

    table_number = serializers.IntegerField(source='table.number', read_only=True)
    seats = serializers.IntegerField(source='table.seats', read_only=True)
    seconds_left = serializers.SerializerMethodField()
    date = serializers.SerializerMethodField()
    time = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = [
            'id', 'table_number', 'seats', 'guest_name', 'phone', 'party_size',
            'date', 'time', 'duration_minutes', 'status', 'seconds_left',
            'created_at',
        ]

    def get_seconds_left(self, obj):
        """How long the PENDING hold still has, for the frontend countdown."""
        if obj.status != Reservation.Status.PENDING or not obj.hold_expires_at:
            return None
        return max(0, int((obj.hold_expires_at - timezone.now()).total_seconds()))

    # The system stores one canonical datetime; the API exposes it as the
    # date/time strings the customer picked, avoiding browser-timezone drift.
    def get_date(self, obj):
        return obj.start_time.strftime('%Y-%m-%d')

    def get_time(self, obj):
        return obj.start_time.strftime('%H:%M')
