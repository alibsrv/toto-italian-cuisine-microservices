from django.contrib import admin

from .models import CustomerProfile, LoyaltyTransaction


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'address')
    search_fields = ('user__email', 'user__first_name', 'phone')


admin.site.register(LoyaltyTransaction)
