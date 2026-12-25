#!/usr/bin/env python3
"""Blind A/B eval, v2: tuned adapter vs prompted base, paired BY PROMPT.

v1 bugs fixed here: outputs are paired per prompt before any shuffling (v1
shuffled the flat list and could pair different prompts); the tuned adapter
loads without the removed adapter_name argument; apply_chat_template uses
return_dict=False. Both sides get the same length cap and sampling settings.

The A/B labels live ONLY in key.json (written to the private eval dir next to
the sheet). Tolu scores each side 1-5 on "sounds like me" and picks the
better one. Pass: tuned wins >= 15 of 20 AND its median score is 4+.
Any invented fact or number fails (prep/eval_checks.py runs first).

Dry runs (--dry-responses) skip the model: jsonl rows {"prompt","tuned","base"}.
"""
import argparse
import json
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from prep.prompting import build_system  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--adapter", default="out/voice/sft")
    p.add_argument("--base", default="unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
    p.add_argument("--prompts", required=True)
    p.add_argument("--out", default="data/private/eval")
    p.add_argument("--facts", default="data/private/facts_card.md")
    p.add_argument("--fewshot", default=None)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--dry-responses", default=None)
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    prompts = [l.strip() for l in open(a.prompts, encoding="utf-8") if l.strip()]
    system = build_system(facts_path=a.facts, fewshot_file=a.fewshot)

    if a.dry_responses:
        by_prompt = {}
        for line in open(a.dry_responses, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                by_prompt[r["prompt"]] = (r["tuned"], r["base"])
        pairs = []
        for pr in prompts:
            if pr not in by_prompt:
                sys.exit(f"dry responses missing prompt: {pr[:60]}")
            pairs.append({"prompt": pr, "tuned": by_prompt[pr][0], "base": by_prompt[pr][1]})
    else:
        from prep.generate_utils import load_model, generate
        pairs = []
        for label, name in ((a.base, "base"), (a.adapter, "tuned")):
            model, tok = load_model(label)
            for pr in prompts:
                pairs.append({"prompt": pr, name: generate(model, tok, pr, system)})
                print(f"{name}: {pr[:40]}...", flush=True)
            del model
            import torch; torch.cuda.empty_cache()
        # merge the two passes BY PROMPT (v1 fix)
        merged = {}
        for r in pairs:
            merged.setdefault(r["prompt"], {}).update({k: v for k, v in r.items() if k != "prompt"})
        pairs = [{"prompt": k, "tuned": v.get("tuned", ""), "base": v.get("base", "")}
                 for k, v in merged.items()]

    rng = random.Random(a.seed)
    lines = ["# Blind A/B sheet", "",
             "For each block: score A and B each 1-5 on \"sounds like me\", mark any",
             "invented fact/number, and circle the better one. Key in key.json (do not peek).", ""]
    key = []
    for block, pr_pair in enumerate(pairs):
        sides = [("A", pr_pair["tuned"]), ("B", pr_pair["base"])]
        rng.shuffle(sides)
        lines += [f"## Block {block}", f"prompt: {pr_pair['prompt']}", "",
                  f"**{sides[0][0]}**", "", sides[0][1], "",
                  f"**{sides[1][0]}**", "", sides[1][1], "",
                  f"score A: _/5  invented? y/n | score B: _/5  invented? y/n | better: A / B", ""]
        key.append({"block": block, "prompt": pr_pair["prompt"],
                    sides[0][0]: "tuned" if sides[0][1] == pr_pair["tuned"] else "base",
                    sides[1][0]: "tuned" if sides[1][1] == pr_pair["tuned"] else "base"})
    with open(os.path.join(a.out, "ab_sheet.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    json.dump(key, open(os.path.join(a.out, "key.json"), "w"), indent=2)
    print(f"eval written: {len(key)} blocks -> {a.out}/ab_sheet.md (key separate)")


main()
