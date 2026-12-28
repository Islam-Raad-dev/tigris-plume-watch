FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    GDAL_CACHEMAX=32 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    TPW_PREVIEW_CACHE_DIR=/tmp/tpw_preview_cache \
    TPW_PREVIEW_CACHE_MAX_BYTES=104857600 \
    TPW_LOG_LEVEL=INFO \
    PORT=8000

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libexpat1 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY scripts ./scripts

RUN pip install --no-cache-dir . \
    && adduser --disabled-password --gecos "" tpw \
    && mkdir -p /tmp/tpw_preview_cache \
    && chown -R tpw:tpw /app /tmp/tpw_preview_cache

USER tpw

EXPOSE 8000

# Single worker is mandatory inside Render Free's 512 MB RAM ceiling (ADR-018).
CMD ["sh", "-c", "exec uvicorn tpw.api.app:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
