#!/usr/bin/env python3
"""K/E/X review flow.

make:  write the review file (every seed piece, full text) for Tolu to mark.
parse: read the marks back. Nothing unmarked reaches training: parse refuses
       until every piece carries K, E, X or H.

Marks:
  K = keep as-is
  E = keep after my edit (paste the edited text on the EDITED lines)
  X = drop
  H = hold out (never trained, never drafted from; reserved for eval)

Works for seed pieces (corpus/final by default) and for drafts (--dir).
The review file and the parsed marks are private data: keep them in
ToXMon/voice-corpus or a gitignored path.
"""
import argparse
import glob
import json
import os
import re
import sys

MARKS = ("K", "E", "X", "H")

HEADER = """# {title}

Mark every piece. Nothing unmarked reaches training or drafting.

- K = keep as-is
- E = keep after my edit: put the edited text on the lines after EDITED:
  (leave a blank line before the next ## heading)
- X = drop
- H = hold out for the blind eval (never trained on)

"""


def collect_files(corpus, ids_file):
    if ids_file:
        ids = [l.strip() for l in open(ids_file, encoding="utf-8")
               if l.strip() and not l.startswith("#")]
    else:
        ids = None
    files = []
    if ids:
        for key in ids:
            hits = sorted(glob.glob(os.path.join(corpus, key + "*.md")))
            if len(hits) != 1:
                sys.exit(f"piece id not unique or missing: {key} ({len(hits)} hits)")
            files.append(hits[0])
    else:
        files = sorted(glob.glob(os.path.join(corpus, "*.md")))
    return files


def cmd_make(args):
    files = collect_files(args.corpus, args.ids_file)
    if not files:
        sys.exit(f"no pieces found under {args.corpus}")
    out = [HEADER.format(title=args.title), ""]
    for path in files:
        stem = os.path.basename(path)[:-3]
        text = open(path, encoding="utf-8").read().strip()
        words = len(text.split())
        out += [f"## {stem}", f"kind: {'post' if stem.startswith(('li-post', 'x-post', 'draft-post')) else 'message'} | words: {words}", "", "---8<---", text, "--->8---", "", "MARK:", "", "EDITED:", "", ""]
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    open(args.out, "w", encoding="utf-8").write("\n".join(out))
    print(f"review file: {len(files)} pieces -> {args.out}")


def cmd_parse(args):
    text = open(args.review, encoding="utf-8").read()
    blocks = re.split(r"^## ", text, flags=re.M)[1:]
    marks = {}
    unmarked = []
    bad_edit = []
    for block in blocks:
        stem = block.splitlines()[0].strip()
        m = re.search(r"^MARK:\s*\[?\s*([KEXHkexh])\s*\]?\s*$", block, re.M)
        if not m:
            unmarked.append(stem)
            continue
        mark = m.group(1).upper()
        entry = {"mark": mark}
        if mark == "E":
            em = re.search(r"^EDITED:\s*\n(.*?)(?=\n\s*\n## |\n\s*\n\Z|\Z)", block, re.M | re.S)
            edited = em.group(1).strip() if em else ""
            edited = re.sub(r"^-{3}8<---$|^-{3}>8---$", "", edited, flags=re.M).strip()
            if edited:
                entry["edited"] = edited
            else:
                bad_edit.append(stem)
        marks[stem] = entry
    if unmarked or bad_edit:
        if unmarked:
            print("UNMARKED (nothing trains until these are marked):")
            for s in unmarked:
                print("  " + s)
        if bad_edit:
            print("MARKED E WITHOUT EDITED TEXT:")
            for s in bad_edit:
                print("  " + s)
        sys.exit(1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(marks, open(args.out, "w", encoding="utf-8"), indent=2)
    counts = {}
    for v in marks.values():
        counts[v["mark"]] = counts.get(v["mark"], 0) + 1
    print(f"parsed {len(marks)} marks: {counts} -> {args.out}")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("make")
    s.add_argument("--corpus", default="corpus/final")
    s.add_argument("--ids-file", default=None, help="one piece id (or unique prefix) per line")
    s.add_argument("--out", default="data/private/seed_review.md")
    s.add_argument("--title", default="Seed review: mark every piece K / E / X / H")
    s.set_defaults(fn=cmd_make)
    s = sub.add_parser("parse")
    s.add_argument("--review", required=True)
    s.add_argument("--out", default="data/private/seed_marks.json")
    s.set_defaults(fn=cmd_parse)
    args = p.parse_args()
    args.fn(args)


main()
