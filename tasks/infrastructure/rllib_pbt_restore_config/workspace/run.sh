#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/runtime:${AUTORLBENCH_PREPARED:?}/pysite${PYTHONPATH:+:$PYTHONPATH}"
exec python3 train.py --seed 31 --iterations 6 --output "${AUTORLBENCH_RESULTS:?}/experiment_logs"
