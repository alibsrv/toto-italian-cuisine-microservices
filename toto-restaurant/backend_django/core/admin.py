from django.contrib import admin

from .models import (
    Category, MenuItem, Driver, Order, OrderItem, Delivery, Review, Payment,
    Ingredient, RecipeItem, Table, Reservation,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer_name', 'status', 'total', 'created_at')
    list_filter = ('status',)
    inlines = [OrderItemInline]


admin.site.register(Category)
admin.site.register(MenuItem)
admin.site.register(Driver)
admin.site.register(Delivery)
admin.site.register(Review)
admin.site.register(Payment)


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ('name', 'quantity', 'unit', 'low_stock_threshold')


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ('id', 'guest_name', 'table', 'party_size', 'start_time', 'status')
    list_filter = ('status',)


admin.site.register(RecipeItem)
admin.site.register(Table)
