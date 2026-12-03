FROM python:3.12.14-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /build

COPY requirements.txt .

RUN python -m venv /opt/venv
RUN /opt/venv/bin/pip install --no-cache-dir --upgrade pip==26.1.2
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12.14-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="Care Guide API"
LABEL org.opencontainers.image.description="Production-ready Care Guide API"
LABEL org.opencontainers.image.version="1.0.0"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/opt/venv/bin:$PATH"
ENV APP_NAME="care-guide-api"
ENV APP_VERSION="1.0.0"
ENV APP_ENV="production"
ENV LOG_LEVEL="INFO"

WORKDIR /app

RUN groupadd --system appgroup && useradd --system --gid appgroup --home-dir /app appuser

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appgroup app/ ./app/

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http' + chr(58) + chr(47) + chr(47) + '127.0.0.1:8080/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
