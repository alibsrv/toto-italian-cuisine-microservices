from django.urls import re_path

from .views import api_proxy, crow_proxy

urlpatterns = [
    # /api/crow/<path>  ->  C++ Crow service
    re_path(r'^crow/(?P<path>.*)$', crow_proxy),
    # /api/<path>       ->  Django backend service
    re_path(r'^(?P<path>.*)$', api_proxy),
]
