# syntax=docker/dockerfile:1
#
# Reliability Modeler API image.
# Build context: repository root
#   docker build -f web/api/Dockerfile -t reliability-modeler-api .
#
# The base image is pinned by digest (python:3.15-slim multi-arch index).
# To refresh: docker buildx imagetools inspect python:3.15-slim
ARG PYTHON_IMAGE=python:3.15-slim@sha256:614f36057c9e5cc2d5e0f537d9e6986170e27bc010d05aefe969ab3e11da9f5f

# ── Builder: install dependencies into a self-contained venv ─────────────────
FROM ${PYTHON_IMAGE} AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build

# requirements.lock (fully pinned, preferred) is optional; fall back to
# requirements.txt when it is absent. The glob makes the COPY tolerate either.
COPY web/api/requirements.txt web/api/requirements.lock* ./

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && if [ -f requirements.lock ]; then REQ=requirements.lock; else REQ=requirements.txt; fi \
    && echo "Installing API dependencies from ${REQ}" \
    && /opt/venv/bin/pip install --only-binary :all: -r "${REQ}"

# ── Runtime: non-root ──────────────────────────────────────────
FROM ${PYTHON_IMAGE} AS runtime

LABEL org.opencontainers.image.title="Reliability Modeler API" \
      org.opencontainers.image.description="Analysis engine and API: reliability growth models from your Sentry errors" \
      org.opencontainers.image.authors="Marwa Trust Mutemasango" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.url="https://github.com/Yoda-Man/reliability-modeler" \
      org.opencontainers.image.source="https://github.com/Yoda-Man/reliability-modeler" \
      org.opencontainers.image.documentation="https://github.com/Yoda-Man/reliability-modeler#readme"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/venv/bin:$PATH \
    CONFIG_DIR=/app/config \
    OUTPUT_DIR=/app/output \
    DEFAULT_CONFIG_PATH=/app/defaults/fault_categories.conf \
    MPLCONFIGDIR=/tmp/matplotlib

RUN useradd --create-home --uid 10001 --user-group appuser

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app

# Engine package + all API modules + bundled default taxonomy
COPY modeler/ /app/modeler/
COPY web/api/*.py /app/
COPY fault_categories.conf /app/defaults/fault_categories.conf

# Writable state lives only in the two volume mount points
RUN mkdir -p /app/config /app/output \
    && chown -R appuser:appuser /app/config /app/output

USER appuser

EXPOSE 8000

VOLUME ["/app/config", "/app/output"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=4).status == 200 else 1)"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
