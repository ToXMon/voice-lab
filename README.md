# voice-lab

Fine-tune a small model to write in Tolu Shekoni's voice — cheaper than managed
fine-tuning. Runs on a rented RTX 4090 (Akash) or free tier GPUs (Kaggle).

- **Full operating brief for agents:** [AGENTS.md](AGENTS.md) (deployment, training, receipts).
- **Corpus prep:** `prep/ingest.py` (LinkedIn export, X archive, GitHub repos) + `prep/style_spec.md` (voice rubric).
- **Training:** `train_lora.py` (SFT then DPO, unsloth 4-bit QLoRA), `gen_rejected.py`, `run_pipeline.sh`.
- **Receipts:** `make_receipts.py` → loss charts, run.json, artifact prompts. No screenshots.
- **Image:** built to `ghcr.io/toxmon/voice-lab:latest` by CI on every push.

Cost math and the three routes (Akash / Kaggle free / RunPod) live in the original
plan doc bundled as `docs/plan.md`.

License: MIT.
