#!/bin/sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec python -m uvicorn medotix.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log
