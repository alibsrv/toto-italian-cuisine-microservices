from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    health_backend, api_index, kitchen_overview,
    CategoryViewSet, MenuItemViewSet, DriverViewSet,
    OrderViewSet, DeliveryViewSet, ReviewViewSet,
    IngredientViewSet, RecipeItemViewSet, TableViewSet, ReservationViewSet,
)

router = DefaultRouter()
router.register(r'categories', CategoryViewSet)
router.register(r'menu-items', MenuItemViewSet)
router.register(r'drivers', DriverViewSet)
router.register(r'orders', OrderViewSet, basename='order')
router.register(r'deliveries', DeliveryViewSet)
router.register(r'reviews', ReviewViewSet)
router.register(r'ingredients', IngredientViewSet)
router.register(r'recipe-items', RecipeItemViewSet)
router.register(r'tables', TableViewSet)
router.register(r'reservations', ReservationViewSet, basename='reservation')

urlpatterns = [
    path('', api_index),
    path('health-backend/', health_backend),
    # The chefs' virtual kitchen (stockpile + cookable portions), staff-only.
    path('api/kitchen/overview/', kitchen_overview),
    path('api/', include(router.urls)),
]
