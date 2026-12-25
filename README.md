# voice-lab

Fine-tune a small model to write in Tolu Shekoni's voice, on a rented GPU,
cheaper than managed fine-tuning. Target: beat a $4-8 managed run.

- **Agent brief:** [AGENTS.md](AGENTS.md) — the full Akash deployment + training
  + receipts playbook. If you are an agent (Instinct or a coding agent), start there.
- **Corpus prep:** `prep/ingest.py` — LinkedIn export, X archive, GitHub repos
  -> `corpus/final/*.md` -> `corpus/dataset/sft.jsonl`.
- **Style rubric:** `prep/style_rubric.md` — Allie K. Miller / Nader Dabit /
  Pieter Levels as the style north, never as training data.
- **Training:** `train_lora.py` (unsloth SFT, then DPO), `gen_rejected.py`,
  `eval_ab.py` (blind A/B), `make_receipts.py` — receipts are data and rendered
  charts, never screenshots.
- **Image:** CI builds `ghcr.io/toxmon/voice-lab:latest` on every push.
- **SDL:** `akash/akash-sdl.yaml` (RTX 4090; tune the bid to market rate first).

License: MIT.
