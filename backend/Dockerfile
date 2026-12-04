# Build context is the REPOSITORY ROOT (see railway.json and docker-compose.yml) so that
# config/orgs and sample_data/ can be copied into the image next to the app.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .
# manage.py commands resolve these relative to the app's parent directory ("/")
COPY config /config
COPY sample_data /sample_data

RUN SECRET_KEY=build-only python manage.py collectstatic --noinput

EXPOSE 8000
# On every start: migrate, refresh roles, optionally seed demo orgs (BOOTSTRAP_DEMO=true), then serve.
# AI calls can take ~30s, hence the 90s worker timeout.
CMD python manage.py migrate --noinput \
 && python manage.py seed_rbac \
 && ( [ "$BOOTSTRAP_DEMO" != "true" ] || python manage.py bootstrap_demo ) \
 && exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --timeout 90 --access-logfile -
