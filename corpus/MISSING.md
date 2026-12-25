# What's missing before a run (v2)

- **Seed marks.** Tolu marks the 33 seed pieces K/E/X/H in the review file
  (seed_review.md). Nothing trains until every piece is marked.
- **Post prompts.** `post_prompts.csv` needs a real task or rough bullets per
  post Tolu keeps (K/E). Build refuses a post without one.
- **Interview.** 20 voice-memo answers (prep/interview_questions.md) so the
  drafting step has raw material. Drafts get K/E/X'd the same way.
- **Held-out.** 10 pieces Tolu wrote or said himself, listed in heldout.txt.
- **X archive (optional).** Own tweets join as targets with sidecar prompts
  when Tolu exports the archive: `ingest.py xarchive <dir> --out data/private/x`.
- **Baseline scoring.** Tolu scores the baseline sheet before any training.
