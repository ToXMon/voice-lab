# AGENTS.md — driving voice-lab on Akash

This file is the full operating brief for an agent (Instinct or any coding agent)
that will deploy and run this training job on Akash. Everything needed is here;
follow the steps in order and record every receipt.

## What this job is

Fine-tune a small LoRA adapter (unsloth, 4-bit QLoRA) so a language model writes
in Tolu Shekoni's voice, for less than the $4-8 a managed service charges. Train
on his three archives (X, GitHub, LinkedIn) in `corpus/`, with a style rubric in
`prep/style_spec.md` that shapes the system prompt and the curation. The run ends
with receipts (data, not screenshots) and rendered artifacts.

## Who holds what

- **Akash wallet + funds:** the driving agent (Instinct) holds it. Never print,
  export, or log private keys or mnemonics. Use the CLI's keyring only.
- **GH_TOKEN:** supplied to the lease at runtime (env var), never baked into the
  image or SDL. It needs `repo` read on ToxMon/voice-corpus (private).
- **Corpus:** `ghcr` image + code here; writing lives in the private repo
  ToxMon/voice-corpus as `corpus.zip` (release v1). The X archive may still be
  pending; `corpus/MISSING.md` inside the zip lists what to add.
- **Spend ceiling:** $5 per run unless Tolu raises it in writing. If a bid or a
  run would exceed it, stop and report.

## Step 0 — verify the image exists

```
gh run list -R ToxMon/voice-lab --workflow docker --limit 1
# expect a completed run; then:
docker manifest inspect ghcr.io/toxmon/voice-lab:latest
```
If the manifest check fails with auth required, the ghcr package is still
private. One-time fix (only Tolu can do it in the UI): open
https://github.com/users/ToxMon/packages/voice-lab/settings → Danger Zone →
Change visibility → Public. Fallback: `docker login ghcr.io` with a PAT that has
`read:packages` on the lease before pulling.

## Step 1 — deploy

```bash
export DSEQ=""; export PROVIDER=""
provider-services keys show main          # confirm the wallet + balance
provider-services tx cert create --from main --overwrite
provider-services tx deployment create akash/akash-sdl.yaml --from main \
  --gas-prices 0.025uakt --gas auto --yes
sleep 15
provider-services query market auction bid list --owner $(provider-services keys show main -a) --dseq $(provider-services tx ...) --state open
```

Notes, in plain terms:

- The CLI version on the box may use slightly different subcommand names
  (`akash` vs `provider-services`, old `--owner/--dseq/--gseq/--oseq` chains).
  Read `provider-services --help` once and adapt flags; the sequence of moves
  stays the same: create cert → create deployment → list open bids → pick a
  provider meeting the GPU requirement AND under the bid ceiling → create lease
  → send manifest (if the CLI splits create/send) → wait for lease active.
- Set the SDL bid (`amount:`) to the CURRENT 4090 market rate before creating.
- Record in the receipt: dseq, provider address, lease id, lease start time.

## Step 2 — data in (if not baked into the release flow)

The entrypoint pulls the corpus from CORPUS_URL using GH_TOKEN. If that URL is
empty or fails, shell in instead:

```bash
provider-services lease-shell <dseq> <gseq> <oseq> <provider> /bin/bash
# inside:
echo "$GH_TOKEN" > /tmp/tok   # never echo it
curl -sL -H "Authorization: Bearer $(cat /tmp/tok)" \
  -o /work/corpus.zip https://github.com/ToxMon/voice-corpus/releases/download/v1/corpus.zip
rm /tmp/tok
cd /work/voice-lab && unzip -q /work/corpus.zip -d .
```

Then either restart the container with RUN_PIPELINE=1, or run `bash run_pipeline.sh`.

## Step 3 — training

`run_pipeline.sh` runs: corpus unzip → `prep/ingest.py build` → SFT (3 epochs)
→ DPO (base-model rewrites as rejected, 1 epoch) → `make_receipts.py`.

- Checkpoints save every 100 steps. On preemption: redeploy, resume by pointing
  `--adapter` at the last checkpoint dir.
- Watch `provider-services lease-logs --follow`. SFT on 4B/4-bit with a few
  hundred pairs should take well under an hour on a 4090; if a run exceeds 2
  hours with no loss movement, kill it, read the logs, fix, redeploy.
- Never log the GH_TOKEN.

## Step 4 — receipts and artifacts OUT

Receipts are data, not screenshots:

- `receipts/run.json` — dseq, provider, lease id, GPU name, start/close times,
  dataset counts, final losses, rate and computed USD.
- `receipts/sft_loss.png`, `receipts/dpo_loss.png` — rendered loss charts.
- `receipts/receipts.md`, `receipts/artifact_prompts.txt` — prompts for a real
  image model to make build-in-public visuals.

Fetch them back through the lease shell (base64 through stdout), e.g.:

```bash
provider-services lease-shell ... "tar czf - -C /work/voice-lab receipts out" | \
  (mkdir -p artifacts && tar xzf - -C artifacts)
```

## Step 5 — close and reconcile

```bash
provider-services tx deployment close --from main --dseq <dseq> --yes
```
Then write `receipts/cost.json`: balance before, balance after, ACT balance
burned, lease hours, USD at the day's AKT price. Teardown is mandatory even on
failure: a forgotten lease burns money.

## Definition of done

1. Adapter saved (`out/voice/dpo` or `out/voice/sft` if DPO was skipped).
2. `receipts/run.json` filled with real lease numbers, cost.json reconciled.
3. Loss charts + artifact prompts saved locally.
4. Pangram eval + blind A/B notes on 10 short drafts (or recorded as skipped and
   why).
5. Deployment closed, zero active leases.

## Honesty rules

- Every number in a receipt comes from the CLI output or trainer_state. If a
  number is unavailable, write `unverified: <reason>` — never estimate silently.
- Report failures as failures with the exact error, not as "nearly worked".
