# syntax=docker/dockerfile:1
# The API and the job worker share this image (DEV-001); the command picks which one runs:
#   API (default):  uvicorn app.main:app ...           (see CMD)
#   worker:         python -m scripts.worker
#   migrations:     alembic upgrade head               (run once per release, before the new API starts)
# Built from the lock file (CQ-002), runs as a non-root user, holds no secrets: every setting comes from the
# environment at run time.

FROM public.ecr.aws/docker/library/python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /venv
COPY requirements.txt /tmp/requirements.txt
RUN /venv/bin/pip install --require-hashes -r /tmp/requirements.txt

FROM public.ecr.aws/docker/library/python:3.12-slim
# Links the GHCR package to the repository (its page, and access for the repository's workflows).
LABEL org.opencontainers.image.source="https://github.com/HamdyElbauomi/Egyptora"
ENV PATH=/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UPLOAD_DIR=/app/uploads
# Debian security fixes published after the base image was built (the CI image scan fails on fixable HIGH/CRITICAL).
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --create-home --home-dir /home/egyptora egyptora
WORKDIR /app
COPY --from=build /venv /venv
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
COPY scripts ./scripts
RUN mkdir -p /app/uploads && chown egyptora:egyptora /app/uploads
USER egyptora
EXPOSE 8000
# Liveness only (REL-001): the load balancer uses /health/ready. The worker turns this off (no HTTP server).
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
# Production server (REL-003). `exec` makes uvicorn PID 1, so it gets the platform's SIGTERM directly: it stops
# taking new connections and lets requests in flight finish (up to GRACEFUL_TIMEOUT seconds; give the platform a
# longer stop timeout, e.g. 30 s). WEB_CONCURRENCY worker processes, each with its own database pool (DB-006:
# db_pool_size + db_max_overflow connections each). Keep-alive outlives the load balancer's idle timeout (60 s
# on AWS) so it never reuses a connection the server just closed. Client IPs (rate limits, logs) come from
# X-Forwarded-For only when the proxy's address is in FORWARDED_ALLOW_IPS: set it to the load balancer's network.
ENV WEB_CONCURRENCY=2 \
    GRACEFUL_TIMEOUT=25 \
    FORWARDED_ALLOW_IPS=127.0.0.1
STOPSIGNAL SIGTERM
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers \"$WEB_CONCURRENCY\" --timeout-graceful-shutdown \"$GRACEFUL_TIMEOUT\" --timeout-keep-alive 75 --proxy-headers"]
