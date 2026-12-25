# AGENTS.md — driving voice-lab (v2)

Full operating brief for an agent (Instinct or any coding agent) working in
this repo. v2 is CODE AND DATA PREP ONLY until Tolu approves a training run.

## The one rule about money

**Any run needs Tolu's approval first: expected under $1, cap $2.** The
trainer itself refuses to start without `--approved` / `TRAIN_APPROVED=1`.
Never rent compute, deploy, or spend without that approval in the thread.
Akash deployment steps from v1 are history; nothing here deploys anything.

## What this job is (v2)

Produce a model that writes LinkedIn posts and public replies in Tolu
Shekoni's voice: an opex leader trained in materials science, writing with
Allie K. Miller's clear structure and generosity, Pieter Levels' bluntness and
numbers, and Nader Dabit's step-first teaching, sounding like Tolu. Message
replies stay supported. v1 failed on data (4,014 GitHub rows of 4,125), on a
fake prompt format, and on never measuring "sounds like me". v2 fixes all
three and gates the spend behind a baseline that can end the project early.

## Data flow (all private data OUT of this repo)

`corpus/` and `data/private/` are gitignored. Private data (export, seed
marks, interview answers, facts card, drafts, pairs, held-out pieces, eval
sheets) lives in the private repo ToxMon/voice-corpus or a local gitignored
path. The public repo and its image carry code, docs and the 33 tracked seed
pieces in `corpus/final` ONLY.

1. `python prep/ingest.py pairs <export_dir> --out data/private/pairs`
   Real pairs: incoming message -> Tolu's reply, per conversation in date
   order. Strips quoted replies and "Sent from" lines, redacts contact
   details, drops dating/sensitive threads. THE BLOCKLIST: four private
   messages were removed from history; every writer refuses their raw-content
   hash (PRIVATE_BLOCKED in prep/ingest.py). Never re-add those messages from
   any export, clone, cache or archive.
2. `python prep/seed_review.py make` -> Tolu marks every one of the 33 seed
   pieces K (keep) / E (keep after his edit) / X (drop) / H (hold out for
   eval). `parse` refuses until every piece is marked; nothing unmarked trains.
3. `python prep/ingest.py post-template` -> Tolu (or the agent with his OK)
   fills a real task/rough bullets per kept post. Build refuses a post
   without one. Never use the opening of the answer as a post prompt.
4. `python prep/ingest.py build --marks ... --pairs ... --post-prompts ...`
   Assembles rows (real pairs + post rows), 90/10 train/val split, updates
   corpus/stats.json and MANIFEST.json, writes a build report.
5. Interview: `prep/interview_questions.md`, 20 voice-memo questions. Answers
   are private. `prep/draft.py` writes drafts from answers + approved seed
   ONLY (open-licensed model, local box; `--mock` for dry runs) -> K/E/X
   review again. Aim: 150-300 kept drafts total with the seed.
6. Held out: 10 pieces Tolu wrote or said himself (heldout.txt) never used in
   training, drafting, or few-shot.

## Eval gates (in order)

1. **Baseline first.** `prep/eval_baseline.py` runs the UNTUNED base
   (unsloth/Qwen2.5-7B-Instruct-bnb-4bit) with the style brief, facts card and
   a few approved samples over the 20 blind test prompts. Tolu scores it.
   Median 4+ and no invented facts => STOP, no fine-tune.
2. **After training: blind A/B.** `eval_ab.py` pairs tuned vs base BY PROMPT,
   randomized, labels only in key.json. Tolu scores 1-5 on "sounds like me".
   Pass: tuned wins >= 15 of 20 AND median >= 4. `prep/eval_checks.py` runs
   first: invented numbers, copied training text, sentence length and banned
   phrases vs the style brief, overlap vs the 10 held-out pieces.

## If (and only if) Tolu approves a paid run

Free Kaggle pass can validate the pipeline. A rented GPU (4090, $0.30-0.60/hr)
runs `run_pipeline.sh` stages 5-6: SFT only, 10% val, checkpoints kept for
comparison. Record the receipt (data, not screenshots), close the lease even
on failure, reconcile the cost. The spend ceiling is $2, hard stop.

## Honesty rules

- Every number in a receipt comes from the CLI output or trainer_state; if
  unavailable write `unverified: <reason>`, never estimate silently.
- Report failures as failures with the exact error.
- Never send Tolu's private interview answers or other people's messages to
  an outside provider. Drafting runs on a local/open model only.
