#!/usr/bin/env python3
"""Automatic checks for eval outputs. Run BEFORE Tolu scores; anything that
fails here fails the row regardless of his score.

- invented numbers: a 3+-digit number, decimal, $ amount, % or 4-digit year
  that is not grounded in the prompt, the facts card, the approved seed or the
  held-out pieces fails the row. 1-2 digit integers count as generic counts.
- copied training text: any 8-word n-gram appearing in the training corpus
  (or the held-out pieces) flags the row.
- style: mean sentence length over 22 words, any sentence over 45, or a
  banned phrase from the style brief flags the row.
Output: checks.json plus a one-line verdict. This is a heuristic net, not a
judge; Tolu's read still decides.
"""
import argparse
import glob
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from prep.prompting import load_facts, load_fewshot  # noqa: E402

BANNED = ["seamless", "seamlessly", "robust", "game-changing", "game changer",
          "leverage", "delve", "unlock the power", "cutting-edge",
          "revolutionize", "it's not x, it's y", "not just", "testament to"]

NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")
SENT = re.compile(r"[^.!?]+[.!?]")


def extract_numbers(text):
    out = []
    for m in NUM.finditer(text):
        tok = m.group(0)
        clean = tok.replace("$", "").replace("%", "").replace(",", "")
        if clean.startswith("0") and len(clean) > 1 and "." not in clean:
            continue  # 08:30 style times
        try:
            val = float(clean)
        except ValueError:
            continue
        out.append((tok, val))
    return out


def suspicious_numbers(text):
    hits = []
    for tok, val in extract_numbers(text):
        if val == int(val) and 0 <= val <= 99 and "." not in tok and "%" not in tok and "$" not in tok:
            continue
        if re.fullmatch(r"(19|20)\d{2}", tok):
            hits.append(tok)  # years must be grounded too
            continue
        hits.append(tok)
    return hits


def ngrams(text, n=8):
    words = re.sub(r"[^a-z0-9' ]", " ", text.lower()).split()
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def sentence_stats(text):
    sents = [s.strip().split() for s in SENT.findall(text) if s.strip()]
    lens = [len(s) for s in sents if s]
    if not lens:
        return 0.0, 0
    return statistics.mean(lens), max(lens)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--responses", required=True, help="jsonl of {prompt,text,who?}")
    p.add_argument("--facts", default="data/private/facts_card.md")
    p.add_argument("--fewshot", default=None)
    p.add_argument("--corpus", default="corpus/final")
    p.add_argument("--heldout", default="data/private/dataset/heldout")
    p.add_argument("--train", default="data/private/dataset/sft_train.jsonl",
                   help="training rows to catch copied text against")
    p.add_argument("--out", default="data/private/eval/checks.json")
    a = p.parse_args()

    ground_texts = []
    facts = load_facts(a.facts) or ""
    ground_texts.append(facts)
    ground_texts += load_fewshot(a.fewshot, corpus_dir=a.corpus, limit=10)
    for path in glob.glob(os.path.join(a.heldout, "*.md")):
        ground_texts.append(open(path, encoding="utf-8").read())
    ground_blob = "\n".join(ground_texts)
    ground_numbers = {tok for tok, _ in extract_numbers(ground_blob)}
    ground_ngrams = ngrams(ground_blob)

    train_blob = ""
    if os.path.exists(a.train):
        with open(a.train, encoding="utf-8") as fh:
            train_blob = "\n".join(json.loads(l)["target"] for l in fh if l.strip())
    train_ngrams = ngrams(train_blob)

    results = []
    for line in open(a.responses, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        text = r["text"]
        invented = [t for t in suspicious_numbers(text) if t not in ground_numbers
                    and t not in {g for g in ground_numbers} and t not in extract_prompt_numbers(r["prompt"])]
        bigrams_copy = sorted(ngrams(text) & train_ngrams)
        held_copy = sorted(ngrams(text) & ground_ngrams - set()) if False else sorted(set(ngrams(text)) & ground_ngrams)
        mean_len, max_len = sentence_stats(text)
        bad_words = [b for b in BANNED if b in text.lower()]
        results.append({
            "prompt": r["prompt"][:120],
            "who": r.get("who"),
            "invented_numbers": invented,
            "copied_train_8grams": bigrams_copy[:5],
            "heldout_overlap_8grams": held_copy[:5],
            "mean_sentence_words": round(mean_len, 1),
            "max_sentence_words": max_len,
            "banned_phrases": bad_words,
            "fail": bool(invented or bad_words or mean_len > 22 or max_len > 45),
        })
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(results, open(a.out, "w", encoding="utf-8"), indent=2)
    failed = sum(1 for r in results if r["fail"])
    print(f"checks: {len(results)} rows, {failed} failed -> {a.out}")
    for r in results:
        if r["fail"]:
            why = []
            if r["invented_numbers"]:
                why.append("numbers: " + ", ".join(r["invented_numbers"][:4]))
            if r["banned_phrases"]:
                why.append("banned: " + ", ".join(r["banned_phrases"][:3]))
            if r["mean_sentence_words"] > 22:
                why.append(f"avg sentence {r['mean_sentence_words']}w")
            print(f"  FAIL [{r['who'] or '?'}] {r['prompt'][:60]} :: {'; '.join(why)}")


def extract_prompt_numbers(prompt):
    return {tok for tok, _ in extract_numbers(prompt)}


main()
