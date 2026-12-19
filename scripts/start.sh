#!/usr/bin/env bash
set -euo pipefail
ROLE="${ROLE:-api}"
if [ "$ROLE" = "mock" ]; then
  exec toolscale mock --port "${PORT:-8080}"
fi
if [ "${RUN_INGEST_ON_START:-0}" = "1" ]; then
  toolscale ingest
fi
exec toolscale serve --port "${PORT:-8000}"
