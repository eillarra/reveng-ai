FROM python:3.15-slim AS builder

# mysqlclient ships no Linux wheel, so it is compiled from source here.
RUN apt-get update && \
  apt-get install -y --no-install-recommends build-essential default-libmysqlclient-dev pkg-config && \
  rm -rf /var/lib/apt/lists/*

# uv is only needed at build time. It is copied to /usr/bin so the runtime stage
# can take /usr/local/bin wholesale (console scripts: gunicorn, huey, django-admin)
# without dragging the uv binary into the final image.
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/bin/uv

WORKDIR /app

# Lockfile + project metadata only: a code change must never invalidate this layer.
COPY uv.lock pyproject.toml /app/
# --compile-bytecode trades image size for cold-start import time.
RUN /usr/bin/uv export --no-dev --no-emit-project | \
  /usr/bin/uv pip install --system --no-cache --compile-bytecode -r /dev/stdin

FROM python:3.15-slim

# Release identifier for Sentry; Nomad has no access to the app commit.
ARG GIT_REV=""
ENV GIT_REV=${GIT_REV}

EXPOSE 5000

# Runtime half of the mysqlclient build: the shared library only.
RUN apt-get update && \
  apt-get install -y --no-install-recommends libmariadb3 && \
  rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.15/site-packages /usr/local/lib/python3.15/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

WORKDIR /app

COPY . /app

# Nomad has no predeploy hook: bake the collected static files into the image.
# Production settings so whitenoise gets its hashed manifest; no DB/S3 access at build.
RUN DJANGO_ENV=production DJANGO_SECRET_KEY=build python manage.py collectstatic --noinput
