FROM python:3.14-slim AS python-builder
RUN apt-get update && \
  apt-get install -y build-essential default-libmysqlclient-dev pkg-config && \
  rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY uv.lock pyproject.toml /app/
RUN uv export --no-dev --no-emit-project > requirements.txt && \
    uv pip install --system --no-cache -r requirements.txt

FROM python:3.14-slim AS production
EXPOSE 5000
RUN apt-get update && \
  apt-get install -y --no-install-recommends libmariadb3 && \
  rm -rf /var/lib/apt/lists/*
COPY --from=python-builder /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY --from=python-builder /usr/local/bin /usr/local/bin
COPY . /app
WORKDIR /app
