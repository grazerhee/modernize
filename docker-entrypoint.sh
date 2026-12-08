#!/bin/sh
set -e

if [ "$1" = 'gunicorn' ]; then
    python manage.py migrate --noinput
fi

if [ "x$DJANGO_LOAD_INITIAL_DATA" = 'xon' ]; then
    python manage.py load_initial_data
fi

exec "$@"
