import os
import random
import string

import dj_database_url

from .base import *  # noqa: F403

DEBUG = os.getenv('DJANGO_DEBUG', 'off') == 'on'

# DJANGO_SECRET_KEY *should* be specified in the environment. If it's not, generate an ephemeral key.
if 'DJANGO_SECRET_KEY' in os.environ:
    SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
else:
    # Use if/else rather than a default value to avoid calculating this if we don't need it
    print("WARNING: DJANGO_SECRET_KEY not found in os.environ. Generating ephemeral SECRET_KEY.")
    SECRET_KEY = ''.join([random.SystemRandom().choice(string.printable) for i in range(50)])

# Make sure Django can detect a secure connection properly behind a proxy (Heroku etc.):
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Redirect all requests to HTTPS
SECURE_SSL_REDIRECT = os.getenv('DJANGO_SECURE_SSL_REDIRECT', 'off') == 'on'

# Accept all hostnames, since we don't know in advance which hostname will be used for any given Heroku instance.
# IMPORTANT: Set this to a real hostname when using this in production!
# See https://docs.djangoproject.com/en/6.0/ref/settings/#allowed-hosts
ALLOWED_HOSTS = os.getenv('DJANGO_ALLOWED_HOSTS', '*').split(';')
CSRF_TRUSTED_ORIGINS = [o for o in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(';') if o]

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Base URL used in admin notification emails
WAGTAILADMIN_BASE_URL = os.getenv('WAGTAILADMIN_BASE_URL', 'http://localhost:8000')

# DATABASE_URL, e.g. postgres://user:password@host/name (unset: the SQLite file from base.py)
DATABASES['default'].update(dj_database_url.config(conn_max_age=500))
if DATABASES['default']['ENGINE'] == 'django.db.backends.postgresql':
    # Wagtail's PostgreSQL search index uses SearchVectorField / GinIndex.
    INSTALLED_APPS.append('django.contrib.postgres')

# CACHE_URL, e.g. redis://redis:6379 (unset: Django's default in-memory cache)
if os.getenv('CACHE_URL'):
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': os.environ['CACHE_URL'],
        }
    }

# ELASTICSEARCH_URL, e.g. https://user:password@search.example.com:9200 (unset: database search)
if os.getenv('ELASTICSEARCH_URL'):
    WAGTAILSEARCH_BACKENDS = {
        'default': {
            'BACKEND': 'wagtail.search.backends.elasticsearch8',
            'URLS': [os.environ['ELASTICSEARCH_URL']],
            'INDEX': 'bakerydemo',
        }
    }

# Static files: collected at build time and served by WhiteNoise.
MIDDLEWARE.insert(MIDDLEWARE.index('django.middleware.security.SecurityMiddleware') + 1,
                  'whitenoise.middleware.WhiteNoiseMiddleware')
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

# Media files: local disk (served by Django, see urls.py), or S3 / Google Cloud Storage.
# ponytail: Django serving local media is fine for a demo; use a bucket or a web server for real traffic.
SERVE_MEDIA = True

if 'AWS_STORAGE_BUCKET_NAME' in os.environ:
    AWS_STORAGE_BUCKET_NAME = os.environ['AWS_STORAGE_BUCKET_NAME']
    AWS_S3_REGION_NAME = os.getenv('AWS_REGION') or None
    AWS_S3_CUSTOM_DOMAIN = '%s.s3.amazonaws.com' % AWS_STORAGE_BUCKET_NAME
    MEDIA_URL = 'https://%s/' % AWS_S3_CUSTOM_DOMAIN
    STORAGES['default'] = {'BACKEND': 'storages.backends.s3.S3Storage'}
    SERVE_MEDIA = False

if 'GS_BUCKET_NAME' in os.environ:
    GS_BUCKET_NAME = os.environ['GS_BUCKET_NAME']
    GS_PROJECT_ID = os.getenv('GS_PROJECT_ID')
    GS_DEFAULT_ACL = 'publicRead'
    STORAGES['default'] = {'BACKEND': 'storages.backends.gcloud.GoogleCloudStorage'}
    SERVE_MEDIA = False

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
        },
    },
}
