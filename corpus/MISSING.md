# Corpus gaps (v1)

- **X archive: pending.** Tolu must download it: X -> Settings -> Your account ->
  Download an archive of your data. Unzip and run
  `python prep/ingest.py xarchive <archive_dir> --out corpus/final`, rebuild the
  zip, and cut release v2. Until then this corpus is LinkedIn + GitHub only.
- **Pruning needed (curation, timour's mistake 1):** a chunk of the GitHub files
  are agent-generated READMEs and docs, not Tolu's hand writing. Before the real
  voice run, skim `MANIFEST.json` and delete any file that does not read like
  Tolu. The curation rubric is prep/style_spec.md.
- **DPO rejected pairs:** generated on the box by gen_rejected.py from the SFT
  prompts; nothing to upload.
