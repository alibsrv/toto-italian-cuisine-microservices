"""The gateway's whole job: forward HTTP requests to the right backend and
hide the internal network topology from the browser.

  /api/crow/<path>  ->  C++ Crow service
  /api/<path>       ->  Django backend service
"""

import datetime

import requests
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods


@require_http_methods(["GET"])
def health(request):
    return JsonResponse({
        'status': 'ok',
        'service': 'gateway',
        'timestamp': datetime.datetime.now().isoformat(),
    })


def _forward(request, url):
    """Send the incoming request on to `url` and relay the response back."""
    fwd_headers = {}
    if request.content_type:
        fwd_headers['Content-Type'] = request.content_type
    if request.headers.get('Authorization'):
        fwd_headers['Authorization'] = request.headers['Authorization']

    # Present a clean Host header to the upstream service. Docker service names
    # contain underscores (e.g. "backend_django"), which Django rejects per
    # RFC 1034/1035 even when ALLOWED_HOSTS = ['*'] — the underscore fails host
    # validation before the allow-list is ever consulted. Overriding Host is
    # standard reverse-proxy behaviour (nginx's proxy_set_header Host). The TCP
    # connection still uses the real service name from the URL, so routing is
    # unaffected; only the HTTP Host header the backend sees changes.
    fwd_headers['Host'] = 'localhost'

    try:
        resp = requests.request(
            method=request.method,
            url=url,
            headers=fwd_headers,
            data=request.body,
            params=request.GET.dict(),
            timeout=30,
        )
        return HttpResponse(
            content=resp.content,
            status=resp.status_code,
            content_type=resp.headers.get('Content-Type', 'application/json'),
        )
    except requests.exceptions.ConnectionError:
        return JsonResponse({'error': 'Upstream service unavailable'}, status=503)


@csrf_exempt
def api_proxy(request, path=''):
    """Everything under /api/ (except /api/crow/) goes to the Django backend."""
    url = f"{settings.BACKEND_DJANGO_URL}/api/{path}"
    return _forward(request, url)


@csrf_exempt
def crow_proxy(request, path=''):
    """Forward /api/crow/<path> to the C++ Crow service. Crow routes have no
    trailing slash, so we strip it before forwarding."""
    url = f"{settings.CROW_BACKEND_URL}/{path}".rstrip('/')
    return _forward(request, url)
