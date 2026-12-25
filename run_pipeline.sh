#!/bin/bash
# voice-lab v2 pipeline. Every stage that spends money is gated.
# SPEND RULE: any run needs Tolu's approval first; expected under $1, cap $2.
set -e
cd "$(dirname "$0")"
PRIVATE=${PRIVATE:-data/private}

echo "== stage 1: pairs from the LinkedIn export (local, free) =="
[ -d "$PRIVATE/pairs" ] || python prep/ingest.py pairs li-net/linkedin_data --out "$PRIVATE/pairs"

echo "== stage 2: seed review (MANUAL: Tolu marks K/E/X/H) =="
if [ ! -f "$PRIVATE/seed_marks.json" ]; then
  [ -f "$PRIVATE/seed_review.md" ] || python prep/seed_review.py make --out "$PRIVATE/seed_review.md"
  echo "STOP: $PRIVATE/seed_review.md needs Tolu's marks, then:"
  echo "  python prep/seed_review.py parse --review $PRIVATE/seed_review.md --out $PRIVATE/seed_marks.json"
  exit 0
fi

echo "== stage 3: build the dataset =="
[ -f "$PRIVATE/dataset/sft_train.jsonl" ] || python prep/ingest.py build \
  --marks "$PRIVATE/seed_marks.json" --pairs "$PRIVATE/pairs" \
  --post-prompts "$PRIVATE/post_prompts.csv" --heldout "$PRIVATE/heldout.txt" \
  --out "$PRIVATE/dataset"

echo "== stage 4: baseline-first gate (free: base model + brief + facts) =="
if [ ! -f "$PRIVATE/eval/baseline_scored.md" ]; then
  [ -f "$PRIVATE/eval/baseline_responses.json" ] || python prep/eval_baseline.py \
    --prompts "$PRIVATE/eval/test_prompts.txt" --out "$PRIVATE/eval" --fewshot "$PRIVATE/fewshot.txt"
  echo "STOP: send $PRIVATE/eval/baseline_sheet.md to Tolu. If the baseline passes"
  echo "      (median 4+, no invented facts) there is NO fine-tune."
  exit 0
fi

echo "== stage 5: SFT (COSTS MONEY: needs Tolu's approval, expected under \$1, cap \$2) =="
if [ "${TRAIN_APPROVED:-0}" != "1" ]; then
  echo "STOP: no approval on file. Tolu approves, then: TRAIN_APPROVED=1 bash run_pipeline.sh"
  exit 0
fi
[ -d out/voice/sft ] || python train_lora.py --data "$PRIVATE/dataset/sft_train.jsonl" \
  --val "$PRIVATE/dataset/sft_val.jsonl" --facts "$PRIVATE/facts_card.md" \
  --fewshot "$PRIVATE/fewshot.txt" --out out/voice/sft --approved

echo "== stage 6: blind A/B eval =="
python eval_ab.py --adapter out/voice/sft --prompts "$PRIVATE/eval/test_prompts.txt" \
  --out "$PRIVATE/eval" --fewshot "$PRIVATE/fewshot.txt"
python prep/eval_checks.py --responses <(python - <<'PY'
import json
key = json.load(open("data/private/eval/key.json"))
rows = json.load(open("data/private/eval/ab_responses.json"))
PY
) --out "$PRIVATE/eval/checks.json" 2>/dev/null || echo "auto checks: fill in after the A/B run (see prep/eval_checks.py)"

echo "== stage 7: Tolu scores ab_sheet.md; pass = tuned wins >=15/20 AND median 4+ =="
echo "PIPELINE DONE (post-score review pending)"
