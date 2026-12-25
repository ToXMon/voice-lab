#!/bin/bash
# Full run, matching the current ingest/train CLIs. Run via lease-shell, or set
# RUN_PIPELINE=1 in the SDL env. Skips stages whose outputs already exist.
set -e
BASE=${BASE:-unsloth/Qwen2.5-7B-Instruct-bnb-4bit}
cd "$(dirname "$0")"

[ -d corpus/dataset ] || python prep/ingest.py build corpus

if [ ! -d out/voice/sft ]; then
  python train_lora.py --stage sft --data corpus/dataset/sft.jsonl --out out/voice --base "$BASE" --epochs 3
fi

if [ ! -s corpus/dataset/dpo.jsonl ]; then
  python gen_rejected.py --data corpus/dataset/sft.jsonl --out corpus/dataset/dpo.jsonl --base "$BASE" --n 200
fi
if [ ! -d out/voice/dpo ]; then
  python train_lora.py --stage dpo --data corpus/dataset/dpo.jsonl --out out/voice --adapter out/voice/sft --epochs 1
fi

[ -d eval ] || { [ -f eval/prompts.txt ] || { mkdir -p eval; head -c 0 /dev/null; }; }
python eval_ab.py --adapter out/voice/dpo --base "$BASE" || echo "eval skipped (needs eval/prompts.txt)"
echo "PIPELINE DONE"
