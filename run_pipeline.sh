#!/bin/bash
# Full run: corpus in -> SFT -> DPO -> receipts. Idempotent-ish: skips a stage
# whose adapter already exists (so preemption resumes are cheap).
set -e
cd /work/voice-lab
BASE=${BASE:-unsloth/Qwen3-4B-Instruct-unsloth-bnb-4bit}

if [ -n "${CORPUS_URL:-}" ] && [ ! -d corpus ]; then
  echo "downloading corpus"
  curl -sL -H "Authorization: Bearer ${GH_TOKEN}" -o /tmp/corpus.zip "$CORPUS_URL"
  unzip -q /tmp/corpus.zip -d .
fi

if [ ! -d data ]; then
  python prep/ingest.py build --corpus corpus --out data
fi

if [ ! -d out/voice/sft ]; then
  python train_lora.py --stage sft --data data/sft.jsonl --out out/voice --base "$BASE" --epochs 3
fi

if [ ! -d out/voice/dpo ] && [ -s data/dpo.jsonl ]; then
  python gen_rejected.py --data data/sft.jsonl --out data/dpo.jsonl --base "$BASE" || echo "DPO rejected gen failed; skipping DPO"
  [ -s data/dpo.jsonl ] && python train_lora.py --stage dpo --data data/dpo.jsonl --out out/voice --adapter out/voice/sft --epochs 1
fi

python make_receipts.py --out receipts --run-dir out/voice
echo "PIPELINE DONE"
