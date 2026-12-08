FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# Every dependency ships as a manylinux wheel (Pillow, psycopg[binary]): no compilers needed.
COPY requirements/ /requirements/
RUN python -m venv /venv && /venv/bin/pip install -r /requirements/production.txt

RUN useradd --create-home --uid 1000 app
WORKDIR /code
COPY . /code/

ENV PATH=/venv/bin:$PATH \
    DJANGO_SETTINGS_MODULE=bakerydemo.settings.production \
    DJANGO_DEBUG=off

# Static files are collected into the image and served by WhiteNoise.
RUN DJANGO_SECRET_KEY=collectstatic python manage.py collectstatic --noinput

# Uploaded and generated images live in a volume owned by the app user.
RUN mkdir -p /code/bakerydemo/media/images /code/bakerydemo/media/original_images \
    && chown -R app:app /code/bakerydemo/media
VOLUME ["/code/bakerydemo/media"]

USER app
EXPOSE 8000

ENTRYPOINT ["/code/docker-entrypoint.sh"]
# gunicorn listens on all interfaces *inside* the container; publish the port on 127.0.0.1 (see docker-compose.yml).
CMD ["gunicorn", "bakerydemo.wsgi", "--bind", ":8000", "--workers", "2", "--threads", "4", "--access-logfile", "-"]
