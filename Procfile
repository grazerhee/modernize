release: python manage.py migrate --noinput
web: gunicorn bakerydemo.wsgi --workers 2 --threads 4
