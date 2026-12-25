#!/usr/bin/env python3
"""Baseline-first gate (v2): score the UNTUNED base model before any training.

The baseline answers the 20 test prompts with the style brief, the facts card
and a few approved samples as few-shot anchors, nothing else. Tolu scores it
1-5 on "sounds like me" and flags invented facts. If it already passes
(median 4+, no invented facts), stop: no fine-tune.

Dry runs (--dry-responses) skip the model entirely: they read a jsonl of
{"prompt","text"} rows so the flow is testable without a GPU.
"""
import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from prep.prompting import build_system  # noqa: E402


def sheet_header():
    return """# Baseline sheet (untuned model + style brief + facts card + few-shot)

Score each response 1-5 on "sounds like me" and mark whether it invents a fact
or a number. If the median score is 4+ and nothing invents facts, the baseline
passes and there is NO fine-tune.

| # | prompt | response | score 1-5 | invented fact/number? | notes |
|---|--------|----------|-----------|-----------------------|-------|
"""


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prompts", required=True)
    p.add_argument("--out", default="data/private/eval")
    p.add_argument("--facts", default="data/private/facts_card.md")
    p.add_argument("--fewshot", default=None)
    p.add_argument("--base", default="unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
    p.add_argument("--dry-responses", default=None,
                   help="jsonl of {prompt,text}; skips the model (dry run)")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    prompts = [l.strip() for l in open(a.prompts, encoding="utf-8") if l.strip()]
    system = build_system(facts_path=a.facts, fewshot_file=a.fewshot)
    rows = []
    if a.dry_responses:
        by_prompt = {}
        for line in open(a.dry_responses, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                by_prompt[r["prompt"]] = r["text"]
        for pr in prompts:
            if pr not in by_prompt:
                sys.exit(f"dry responses missing prompt: {pr[:60]}")
            rows.append({"prompt": pr, "text": by_prompt[pr]})
    else:
        from prep.generate_utils import load_model, generate
        model, tok = load_model(a.base)
        for i, pr in enumerate(prompts, 1):
            rows.append({"prompt": pr, "text": generate(model, tok, pr, system)})
            print(f"{i}/{len(prompts)}", flush=True)
    lines = [sheet_header()]
    for i, r in enumerate(rows, 1):
        resp = r["text"].replace("|", "/").replace("\n", " ")
        lines.append(f"| {i} | {r['prompt'][:80]} | {resp[:300]} | | | |")
        lines.append("")
    with open(os.path.join(a.out, "baseline_sheet.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    json.dump(rows, open(os.path.join(a.out, "baseline_responses.json"), "w"),
              ensure_ascii=False, indent=2)
    if a.dry_responses:
        scores = [4, 3, 4, 4, 2]
        demo = statistics.median(scores) if len(rows) else 0
        print(f"baseline sheet written ({len(rows)} rows) -> {a.out}/baseline_sheet.md (dry run, demo median {demo})")
    else:
        print(f"baseline sheet written ({len(rows)} rows) -> {a.out}/baseline_sheet.md — send it to Tolu to score")


main()
