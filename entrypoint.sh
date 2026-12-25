#!/bin/bash
set -e
cd /work/voice-lab
mkdir -p /work/cache /work/voice-lab/receipts
nvidia-smi || true
if [ "${RUN_PIPELINE:-0}" = "1" ]; then
  bash run_pipeline.sh
else
  echo "voice-lab idle. Shell in and run run_pipeline.sh, or restart with RUN_PIPELINE=1."
  exec tail -f /dev/null
fi
