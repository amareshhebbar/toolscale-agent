FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends curl git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/api/toolscale apps/api/toolscale
RUN pip install ./apps/api
COPY specs specs
COPY kb/seed kb/seed
COPY eval eval
COPY scripts scripts
COPY router router
ARG FETCH_EXTRA_SPECS=1
ARG DOWNLOAD_MODELS=0
RUN if [ "$FETCH_EXTRA_SPECS" = "1" ]; then bash scripts/fetch_specs.sh; fi
RUN if [ "$DOWNLOAD_MODELS" = "1" ]; then bash scripts/download_models.sh; fi
ENV SPECS_DIR=/app/specs KB_DIR=/app/kb EVAL_DIR=/app/eval MODELS_DIR=/app/models DATA_DIR=/app/data
RUN mkdir -p /app/data /app/models && toolscale ingest && rm -f /app/data/toolscale.db
RUN chmod +x scripts/start.sh
EXPOSE 8000
CMD ["scripts/start.sh"]
