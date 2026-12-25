# Plan: beat the $4-8 voice fine-tune

Timour's weekend result: LoRA SFT+DPO on Tinker, $4 SFT, $4-8 all-in, output
passes Pangram. His four data mistakes are the checklist:
1. only hand-written text in the dataset (one AI-edited draft biases the voice);
2. pairs, not just finals (rough notes -> final);
3. never train on "rewrite this AI paragraph" outputs — simplify to notes first;
4. blind the eval (shuffle voice model vs prompted baseline), plus Pangram.

Routes: Akash 4090 ~$0.30-0.60/hr -> $1-3 all-in; Kaggle free $0; RunPod/Vast
community ~$0.20-0.40/hr. Base model: Qwen2.5-7B-Instruct (unsloth 4-bit mirror; ungated)
(ungated, Apache-2.0). Target 200-500 clean pairs to start.

## Workbook layer (added Dec 25, 2026)
Career-narrative + conversation-craft QA pairs paraphrased in Tolu's voice from two MasterClass
workbooks (Welteroth, Stephanopoulos). Source of truth: prep/workbooks/workbook_layer.md, ingested
with `workbooks prep/workbooks/workbook_layer.md`. Raw workbook text never enters the corpus or repo.
- Dec 25: docs/corpus-strategy.md written: the workbook layer's role (career narrative + client craft), mix shares (~80% voice / ~15% craft / rubric-only style refs), eval plan, and the hold-training-until-corpus-v2 rule.

## v2 rebuild (Dec 25, 2026)

Tolu's verdict on v1: 4,125 rows but only 111 were LinkedIn writing (4,014
GitHub files, ~73% from forks and PMP course transcripts); the build prompt
was fake ("Write a short piece about: " + first 80 chars) so the model learned
to continue documents; DPO took the first 200 rows alphabetically with no
LinkedIn and mixed formats; "sounds like me" was never measured.

v2: strip to 33 seed pieces (messages + posts) reviewed K/E/X/H; training
inputs are real pairs (incoming message -> Tolu's reply) and posts with real
task prompts; style brief + facts card replace the "8 years" system prompt;
interview (20 voice-memo questions) + drafts from an open model for K/E/X
review (aim 150-300 kept); 10 held-out pieces; baseline-first blind eval that
can stop before training; SFT only, 10% val, checkpoints kept; the v1 trainer
bugs fixed (processing_class, return_dict=False, adapter_name, prompt pairing).
Spend rule: any run needs Tolu's approval first, expected under $1, cap $2.
Details: docs/corpus-strategy.md (layer roles), README, AGENTS.md.
