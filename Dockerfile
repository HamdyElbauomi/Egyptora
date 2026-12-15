# syntax=docker/dockerfile:1
# The API and the job worker share this image (DEV-001); the command picks which one runs:
#   API (default):  uvicorn app.main:app ...           (see CMD)
#   worker:         python -m scripts.worker
#   migrations:     alembic upgrade head               (run once per release, before the new API starts)
# Built from the lock file (CQ-002), runs as a non-root user, holds no secrets: every setting comes from the
# environment at run time.

FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /venv
COPY requirements.txt /tmp/requirements.txt
RUN /venv/bin/pip install --require-hashes -r /tmp/requirements.txt

FROM python:3.12-slim
ENV PATH=/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UPLOAD_DIR=/app/uploads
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
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
