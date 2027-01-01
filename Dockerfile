# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.16 /uv /bin/uv

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN uv venv /opt/venv --python 3.12 \
    && uv pip install --python /opt/venv/bin/python --no-cache ".[all,postgres]"


FROM python:3.12-slim AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AIH_CONFIG=/app/config.yaml

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin harness

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY config.yaml ./config.yaml
COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
COPY src ./src

RUN mkdir -p /app/data && chown -R harness:harness /app

USER harness

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/api/v1/health', timeout=2).status == 200 else 1)"]

CMD ["sh", "-c", "alembic upgrade head && ai-harness serve --host 0.0.0.0 --port 8080"]
