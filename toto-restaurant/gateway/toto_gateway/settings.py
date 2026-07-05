"""
Settings for the Toto gateway service.

The gateway is a thin, stateless HTTP proxy: the browser only ever talks to it,
and it forwards requests to the Django backend and the C++ Crow service. It has
no database of its own, which is why it's a separate, simple service.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / '.env')
except ImportError:
    pass

SECRET_KEY = 'django-insecure-toto-gateway-change-me-fedcba9876543210'
DEBUG = True
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.staticfiles',  # required by runserver
    'corsheaders',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'toto_gateway.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {'context_processors': []},
    },
]

WSGI_APPLICATION = 'toto_gateway.wsgi.application'

# The gateway has no models, but Django requires a DATABASES setting, so we
# point it at an in-memory SQLite that is never actually used.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'

# Where the gateway forwards requests. In docker-compose these resolve to the
# other containers by service name; locally they default to localhost ports.
BACKEND_DJANGO_URL = os.environ.get('BACKEND_DJANGO_URL', 'http://localhost:8001')
CROW_BACKEND_URL = os.environ.get('CROW_BACKEND_URL', 'http://localhost:9000')

# Allow the React dev server (port 3000) to call the gateway from the browser.
CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
    'http://frontend:3000',
]
