from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.register),
    path('login/', views.login),
    path('me/', views.me),
    path('reset-password/', views.reset_password),
    path('change-password/', views.change_password),
    path('loyalty/', views.loyalty),
]
