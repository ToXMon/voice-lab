# voice-lab (v2)

Fine-tune a small model to write posts and replies in Tolu Shekoni's voice,
with a baseline-first blind eval that can stop the whole thing before any
money is spent.

## What v2 is

- **Real pairs only.** An incoming LinkedIn message (prompt) paired with
  Tolu's reply (target); posts paired with a real task or rough bullets from
  a sidecar prompts file. No fake "write about: <first 80 chars>" prompts.
- **Seed set of 33 hand-picked pieces** in `corpus/final` (messages and
  posts), reviewed by Tolu with a K/E/X/H flow. Nothing unmarked trains.
- **Style brief + facts card.** The system prompt is `prep/style_brief.md`
  plus a private facts card; the same assembly is used for training and
  inference (`prep/prompting.py`).
- **Baseline-first eval.** The untuned base model answers the 20 blind test
  prompts first. If it already passes (median 4+/5 "sounds like me", no
  invented facts), there is NO fine-tune.
- **Blind A/B, paired by prompt.** Tuned vs baseline, labels in a separate
  key file. Pass: tuned wins >= 15 of 20 AND median >= 4. Automatic checks
  catch invented numbers, copied training text, style-brief violations.
- **SFT only.** No DPO in v2. 10% validation split, checkpoints kept.
- **Private data stays private.** Everything derived (pairs, marks, drafts,
  held-out pieces, eval sheets) lives in the private repo ToxMon/voice-corpus
  or a gitignored `data/private/` path. Four private messages were removed
  from history; the ingest refuses their content hashes outright.

## Layout

- `prep/ingest.py` — pairs / xarchive / post-template / build
- `prep/seed_review.py` — the K/E/X/H review file and its parser
- `prep/draft.py` — drafting from interview answers + approved seed (mock mode)
- `prep/eval_baseline.py` — the baseline-first gate
- `eval_ab.py` — blind A/B; `prep/eval_checks.py` — automatic checks
- `train_lora.py` — SFT, approval-gated
- `run_pipeline.sh` — the gated pipeline

## Spend rule

Any run needs Tolu's approval first: expected under $1, cap $2. The trainer
refuses to start without it.

License: MIT.
