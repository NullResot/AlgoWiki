# syntax=docker/dockerfile:1

ARG FRONTEND_BASE_IMAGE=node:22-bookworm-slim
ARG BACKEND_BASE_IMAGE=python:3.12-bookworm
ARG PYPI_INDEX_URL=https://pypi.org/simple
ARG PYPI_TRUSTED_HOST=

FROM ${FRONTEND_BASE_IMAGE} AS frontend-build

ARG VITE_TURNSTILE_SITE_KEY=
ARG VITE_SECONDARY_CAPTCHA_ENABLED=0
ARG VITE_SECONDARY_CAPTCHA_PROVIDER=geetest
ARG VITE_GEETEST_CAPTCHA_ID=

ENV VITE_TURNSTILE_SITE_KEY=${VITE_TURNSTILE_SITE_KEY} \
    VITE_SECONDARY_CAPTCHA_ENABLED=${VITE_SECONDARY_CAPTCHA_ENABLED} \
    VITE_SECONDARY_CAPTCHA_PROVIDER=${VITE_SECONDARY_CAPTCHA_PROVIDER} \
    VITE_GEETEST_CAPTCHA_ID=${VITE_GEETEST_CAPTCHA_ID}

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY frontend/ ./
# Separate the generated illustrations before copying the changing application.
# Keep the exact files emitted by Vite without duplicating them in another layer.
RUN npm run build \
    && mv /app/frontend/dist/wiki-assets /app/wiki-assets

FROM ${BACKEND_BASE_IMAGE}

ARG PYPI_INDEX_URL=https://pypi.org/simple
ARG PYPI_TRUSTED_HOST=

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_INDEX_URL=${PYPI_INDEX_URL}

WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ -n "${PYPI_TRUSTED_HOST}" ]; then pip config set global.trusted-host "${PYPI_TRUSTED_HOST}"; fi \
    && pip install --cache-dir=/root/.cache/pip -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

RUN groupadd --gid 10001 --system algowiki \
    && useradd --uid 10001 --gid 10001 --system --home-dir /app --shell /usr/sbin/nologin algowiki

COPY backend/ /app/backend/
COPY deploy/docker-entrypoint.sh /app/deploy/docker-entrypoint.sh

RUN chmod 0755 /app/deploy/docker-entrypoint.sh \
    && mkdir -p /app/storage /app/storage/logs /app/backend/media /app/backend/staticfiles \
    && cd /app/backend \
    && DJANGO_DEBUG=1 DB_ENGINE=sqlite SQLITE_NAME=/tmp/collectstatic.sqlite3 DJANGO_LOG_DIR=/tmp/collectstatic-logs python manage.py collectstatic --noinput \
    && rm -rf /tmp/collectstatic.sqlite3 /tmp/collectstatic-logs \
    && chown -R algowiki:algowiki /app/storage /app/backend/media /app/backend/staticfiles

# Frontend-only changes must not invalidate collectstatic or repack the Wiki.
COPY --link --from=frontend-build /app/wiki-assets/ /app/frontend/dist/wiki-assets/
COPY --link --from=frontend-build /app/frontend/dist/ /app/frontend/dist/

WORKDIR /app/backend

USER algowiki

RUN test -s /app/frontend/dist/index.html \
    && test -d /app/frontend/dist/assets \
    && test -d /app/frontend/dist/wiki-assets

EXPOSE 8001

CMD ["/app/deploy/docker-entrypoint.sh"]
