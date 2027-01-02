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
    && mv /app/frontend/dist/wiki-assets /app/wiki-assets \
    && node scripts/image-layers.mjs

FROM ${BACKEND_BASE_IMAGE} AS python-base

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

# Collect from the current code and its installed apps. Only the generated
# files are copied from this stage; no build database or logs enter runtime.
FROM python-base AS django-static
COPY backend/ /app/backend/
RUN install -d -m 0750 -o algowiki -g algowiki /app/backend/staticfiles /app/backend/media
USER algowiki
RUN cd /app/backend \
    && DJANGO_DEBUG=1 DB_ENGINE=sqlite SQLITE_NAME=/tmp/collectstatic.sqlite3 \
       DJANGO_LOG_DIR=/tmp/collectstatic-logs python manage.py collectstatic --noinput

FROM python-base AS runtime

# Keep large, infrequently changing content at the start of the layer chain.
COPY --link --from=frontend-build /app/wiki-assets/ /app/frontend/dist/wiki-assets/
COPY --link --from=frontend-build /app/image-layers/replay/ /app/frontend/dist/
COPY --link --from=frontend-build /app/image-layers/libraries/ /app/frontend/dist/
COPY --link --from=django-static --chown=10001:10001 /app/backend/staticfiles/ /app/backend/staticfiles/
COPY --link --from=frontend-build /app/image-layers/images/ /app/frontend/dist/
COPY --link deploy/docker-entrypoint.sh /app/deploy/docker-entrypoint.sh

RUN chmod 0755 /app/deploy/docker-entrypoint.sh \
    && mkdir -p /app/storage/logs /app/backend/media \
    && chown -R algowiki:algowiki /app/storage /app/backend/media

# The common case only changes these last two copies.
COPY --link backend/ /app/backend/
COPY --link --from=frontend-build /app/image-layers/app/ /app/frontend/dist/

WORKDIR /app/backend

USER algowiki

# Check the assembled image against the actual build outputs as the runtime
# user. BuildKit bind mounts are read-only and leave no duplicate files behind.
RUN --mount=type=bind,from=frontend-build,source=/app/frontend/dist,target=/tmp/site-check \
    --mount=type=bind,from=frontend-build,source=/app/wiki-assets,target=/tmp/wiki-check \
    --mount=type=bind,from=django-static,source=/app/backend/staticfiles,target=/tmp/static-check \
    diff -qr -x wiki-assets /tmp/site-check /app/frontend/dist \
    && diff -qr /tmp/wiki-check /app/frontend/dist/wiki-assets \
    && diff -qr /tmp/static-check /app/backend/staticfiles \
    && test -s /app/frontend/dist/index.html \
    && test -s /app/frontend/dist/replay/index.html \
    && test -s /app/frontend/dist/favicon.svg \
    && test -d /app/frontend/dist/assets \
    && test -d /app/frontend/dist/wiki-assets \
    && test -r /app/backend/staticfiles/staticfiles.json \
    && test -w /app/backend/staticfiles \
    && test -w /app/backend/media \
    && test -w /app/storage/logs \
    && test ! -w /app/backend/manage.py \
    && test ! -w /app/frontend/dist/index.html \
    && test -x /app/deploy/docker-entrypoint.sh

EXPOSE 8001

CMD ["/app/deploy/docker-entrypoint.sh"]
