#!/usr/bin/env python3
"""v2 corpus ingest for the voice LoRA.

v2 rules (Tolu, Dec 25 2026):
- Training inputs are REAL pairs: an incoming LinkedIn message (prompt) paired
  with Tolu's reply (target), and posts paired with a real task or rough
  bullets the sidecar prompts file supplies (never the opening of the answer).
- No GitHub files and no workbook Q&A anywhere in the pipeline. The seed set
  lives in corpus/final (message and post pieces only) and nothing unmarked
  (K/E/X/H in the review file) reaches training.
- Four private messages were removed from this repo's history and must never
  come back. Every writer refuses content whose raw hash (computed on the raw
  text, before any cleaning) is in PRIVATE_BLOCKED.
- All v2 data (export, marks, answers, facts card, drafts, pairs, held-out
  pieces, eval sheets) stays OUT of this public repo: ToXMon/voice-corpus or a
  gitignored path (data/private/).

Subcommands:
  pairs <export_dir>        messages.csv -> reply pairs (private out dir)
  xarchive <archive_dir>    X archive -> own posts (private out dir)
  post-template             sidecar CSV stub for post/x prompts
  build                     marks + pairs + prompts -> dataset rows + stats
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

SELF_DEFAULT = "Tolulope Shekoni"

# Private messages removed from all history on Dec 25 2026. Never re-add them
# from any export, clone, cache or archive.
# hash = sha1(re.sub(r"\s+", " ", CONTENT).strip()).hexdigest()[:10]
PRIVATE_BLOCKED = frozenset({
    "18250bc229",
    "386c7bee16",
    "6becdb6a96",
    "c735effd82",
})

SENSITIVE_KEYWORDS = [
    "tinder", "bumble", "hinge", "okcupid", "match.com", "plenty of fish",
    "grindr", "coffee meets bagel", "eharmony", "zoosk", "feeld", "onlyfans",
]

MAX_WORDS = 500  # long targets are dropped in build, not chopped mid-thought


def norm(t):
    return re.sub(r"\s+", " ", t or "").strip()


def raw_hash(content):
    """Content hash on the RAW text, before any cleaning (v2 spec)."""
    return hashlib.sha1(
        re.sub(r"\s+", " ", content or "").strip().encode("utf-8")
    ).hexdigest()[:10]


def load_set_file(path):
    out = set()
    if path and os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#"):
                out.add(line)
    return out


def is_blocked(content, extra):
    return raw_hash(content) in PRIVATE_BLOCKED or raw_hash(content) in extra


RE_QUOTE = re.compile(r"^On .{0,48}, .{0,64} wrote:.*$", re.I | re.M)
RE_SENTFROM = re.compile(r"^\s*Sent from .*$", re.I | re.M)
RE_LI_PROFILE = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/\S+", re.I)
RE_URL = re.compile(r"https?://\S+", re.I)
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
RE_PHONE = re.compile(r"(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}")


def clean(text):
    """Strip quoted replies and Sent-from lines; redact contact details."""
    t = text or ""
    t = RE_QUOTE.split(t)[0]
    t = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith(">"))
    t = RE_SENTFROM.sub("", t)
    t = RE_LI_PROFILE.sub("[profile]", t)
    t = RE_URL.sub("[link]", t)
    t = RE_EMAIL.sub("[email]", t)
    t = RE_PHONE.sub("[phone]", t)
    return t.strip()


def parse_date(s):
    s = (s or "").replace(" UTC", "").strip()
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


def cmd_pairs(args):
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    extra_blocked = {h.lower() for h in load_set_file(args.blocked_file)}
    excluded_convs = load_set_file(args.exclude_file)
    convs = {}
    stats = {"rows_read": 0, "blocked_rows": 0, "excluded_rows": 0,
             "conversations": 0, "pairs": 0, "sensitive_convs": 0}
    for path in glob.glob(os.path.join(args.export_dir, "**", "messages.csv"), recursive=True):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for row in csv.DictReader(fh):
                stats["rows_read"] += 1
                cid = (row.get("CONVERSATION ID") or "").strip()
                content = row.get("CONTENT") or ""
                if cid in excluded_convs:
                    stats["excluded_rows"] += 1
                    continue
                if is_blocked(content, extra_blocked):
                    stats["blocked_rows"] += 1
                    continue
                convs.setdefault(cid, []).append(row)
    pairs = []
    for cid, rows in convs.items():
        joined = norm(" ".join((r.get("CONTENT") or "") for r in rows)).lower()
        if any(k in joined for k in SENSITIVE_KEYWORDS):
            stats["sensitive_convs"] += 1
            continue
        rows.sort(key=lambda r: parse_date(r.get("DATE")))
        prompt_text = None
        for row in rows:
            frm = (row.get("FROM") or "").strip()
            body = clean(row.get("CONTENT") or "")
            if frm == args.self:
                if prompt_text and body:
                    pairs.append({"prompt": prompt_text, "target": body,
                                  "conv": cid, "date": (row.get("DATE") or "").strip(),
                                  "src": "li-msg"})
                    prompt_text = None
            elif body:
                prompt_text = body
        stats["conversations"] += 1
    with open(os.path.join(out_dir, "messages.jsonl"), "w", encoding="utf-8") as fh:
        for p in pairs:
            fh.write(json.dumps(p, ensure_ascii=False) + "\n")
    stats["pairs"] = len(pairs)
    json.dump(stats, open(os.path.join(out_dir, "pairs_stats.json"), "w"), indent=2)
    print(json.dumps(stats))


def cmd_xarchive(args):
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    extra_blocked = {h.lower() for h in load_set_file(args.blocked_file)}
    seen = set()
    kept = skipped_blocked = 0
    candidates = [os.path.join(args.archive_dir, "tweet.js"),
                  os.path.join(args.archive_dir, "data", "tweet.js")]
    paths = [p for p in candidates if os.path.exists(p)]
    if not paths:
        print(f"no tweet.js found under {args.archive_dir}; unzip the X archive first")
        sys.exit(1)
    for path in paths:
        raw = open(path, encoding="utf-8", errors="replace").read()
        raw = raw[raw.index("=") + 1:].strip()
        for item in json.loads(raw):
            tw = item.get("tweet", item)
            text = (tw.get("full_text") or tw.get("text") or "").strip()
            if not text or text.upper().startswith("RT @"):
                continue
            if is_blocked(text, extra_blocked):
                skipped_blocked += 1
                continue
            t = norm(text)
            if len(t.split()) < 5:
                continue
            h = hashlib.sha1(t.lower().encode()).hexdigest()[:12]
            if h in seen:
                continue
            seen.add(h)
            open(os.path.join(out_dir, f"x-post-{h}.md"), "w", encoding="utf-8").write(t + "\n")
            kept += 1
    print(f"x archive: kept {kept} own posts, skipped {skipped_blocked} blocked rows")


def cmd_post_template(args):
    rows = []
    for path in sorted(glob.glob(os.path.join(args.corpus, "li-post-*.md"))):
        rows.append({"file": os.path.basename(path), "prompt": ""})
    if args.x_dir:
        for path in sorted(glob.glob(os.path.join(args.x_dir, "x-post-*.md"))):
            rows.append({"file": os.path.basename(path), "prompt": ""})
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "prompt"])
        w.writeheader()
        w.writerows(rows)
    print(f"post template: {len(rows)} rows -> {args.out} (fill prompt per file)")


def read_stem_text(corpus, stem):
    hits = sorted(glob.glob(os.path.join(corpus, stem + "*.md")))
    if not hits:
        return None, None
    return hits[0], open(hits[0], encoding="utf-8").read().strip()


def resolve_stem(corpus, key):
    """Accept a full stem or a unique id prefix."""
    if os.path.exists(os.path.join(corpus, key + ".md")):
        return key
    hits = sorted(glob.glob(os.path.join(corpus, key + "*.md")))
    if len(hits) == 1:
        return os.path.basename(hits[0])[:-3]
    if len(hits) > 1:
        raise SystemExit(f"ambiguous piece id: {key}")
    return None


def cmd_build(args):
    marks = json.load(open(args.marks, encoding="utf-8"))
    post_prompts = {}
    if args.post_prompts and os.path.exists(args.post_prompts):
        for row in csv.DictReader(open(args.post_prompts, encoding="utf-8-sig")):
            if (row.get("prompt") or "").strip():
                fname = (row.get("file") or "").strip()
                post_prompts[fname.removesuffix(".md")] = row["prompt"].strip()
    heldout_ids = load_set_file(args.heldout)
    pairs = []
    if args.pairs:
        pfile = os.path.join(args.pairs, "messages.jsonl")
        if os.path.exists(pfile):
            pairs = [json.loads(l) for l in open(pfile, encoding="utf-8") if l.strip()]
    extra_blocked = {h.lower() for h in load_set_file(args.blocked_file)}

    os.makedirs(args.out, exist_ok=True)
    heldout_dir = os.path.join(args.out, "heldout")
    os.makedirs(heldout_dir, exist_ok=True)

    report = {"seed_kept": 0, "seed_edited": 0, "seed_dropped": 0, "seed_heldout": 0,
              "edited_missing_fallback": [], "posts_missing_prompt": [],
              "seed_msgs_without_pair": [], "pairs_total": len(pairs),
              "pairs_dropped_by_mark": 0, "pair_rows": 0, "post_rows": 0,
              "too_long_dropped": 0, "dupes": 0}
    # pair-vs-seed matching key: the OPENING WORDS of the cleaned text. The
    # corpus files hold the raw reply (quote tails and contact details intact);
    # the pair target is that reply cleaned. The opening words survive both.
    def match_key(text):
        return " ".join(norm(clean(text)).split()[:8]).lower()

    pair_by_target = {}
    for p in pairs:
        pair_by_target.setdefault(match_key(p["target"]), []).append(p)

    drop_hashes = set()
    seed_texts = []
    rows = []
    for key in sorted(marks):
        stem = resolve_stem(args.corpus, key)
        info = marks.get(key, marks.get(stem))
        if info is None:
            raise SystemExit(f"no mark entry for {key}")
        mark = (info.get("mark") or "").strip().upper()
        if mark not in ("K", "E", "X", "H"):
            raise SystemExit(f"piece {key} has no valid mark (K/E/X/H); nothing unmarked trains")
        stem = stem or key
        path, text = read_stem_text(args.corpus, stem)
        if path is None:
            raise SystemExit(f"seed file not found for {stem}")
        if is_blocked(text, extra_blocked):
            raise SystemExit(f"BLOCKED content detected in {stem}; refusing to touch it")
        if stem in heldout_ids:
            mark = "H"
        if mark == "X":
            report["seed_dropped"] += 1
            drop_hashes.add(match_key(text))
            continue
        if mark == "H":
            report["seed_heldout"] += 1
            open(os.path.join(heldout_dir, stem + ".md"), "w", encoding="utf-8").write(text + "\n")
            continue
        seed_texts.append(text)
        if mark == "E":
            edited = (info.get("edited") or "").strip()
            if edited:
                text = edited
                report["seed_edited"] += 1
            else:
                report["edited_missing_fallback"].append(stem)
                report["seed_kept"] += 1
        else:
            report["seed_kept"] += 1
        kind = "post" if ("post" in stem.lower().split("-", 1)[0]
                          or stem.startswith(("li-post", "x-post", "draft-post"))) else "message"
        if kind == "post":
            prompt = post_prompts.get(stem)
            if not prompt:
                report["posts_missing_prompt"].append(stem)
                continue
            if len(text.split()) > MAX_WORDS:
                report["too_long_dropped"] += 1
                continue
            rows.append({"task": prompt, "target": text,
                         "src": stem.split("-")[0] + "-post", "kind": "post", "from": stem})
            report["post_rows"] += 1
        else:
            hits = pair_by_target.get(match_key(text))
            if not hits:
                report["seed_msgs_without_pair"].append(stem)
                continue
            for p in hits:
                if len(p["target"].split()) > MAX_WORDS:
                    report["too_long_dropped"] += 1
                    continue
                rows.append({"task": p["prompt"], "target": text, "src": "li-msg",
                             "kind": "reply", "from": stem})
                report["pair_rows"] += 1

    final_rows = []
    seen_hash = set()
    for r in rows:
        th = match_key(r["target"])
        if th in drop_hashes:
            report["pairs_dropped_by_mark"] += 1
            continue
        if th in seen_hash:
            report["dupes"] += 1
            continue
        seen_hash.add(th)
        final_rows.append(r)

    # 90/10 validation split, seeded
    import random
    random.seed(42)
    shuffled = final_rows[:]
    random.shuffle(shuffled)
    n_val = max(1, round(len(shuffled) * 0.10)) if len(shuffled) >= 10 else 0
    val, train = shuffled[:n_val], shuffled[n_val:]
    with open(os.path.join(args.out, "sft.jsonl"), "w", encoding="utf-8") as fh:
        for r in shuffled:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(args.out, "sft_train.jsonl"), "w", encoding="utf-8") as fh:
        for r in train:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(args.out, "sft_val.jsonl"), "w", encoding="utf-8") as fh:
        for r in val:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    json.dump(seed_texts, open(os.path.join(args.out, "anchors.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    stats = {"rows": len(shuffled), "train": len(train), "val": len(val),
             "post_rows": report["post_rows"], "pair_rows": report["pair_rows"],
             "seed_kept": report["seed_kept"], "seed_edited": report["seed_edited"],
             "seed_dropped": report["seed_dropped"], "seed_heldout": report["seed_heldout"],
             "words": sum(len(r["target"].split()) + len(r["task"].split()) for r in shuffled)}
    json.dump(stats, open(os.path.join(args.corpus, "..", "stats.json"), "w"), indent=2)
    manifest = sorted(os.path.basename(p) for p in glob.glob(os.path.join(args.corpus, "*.md")))
    json.dump([{"file": f} for f in manifest],
              open(os.path.join(args.corpus, "..", "MANIFEST.json"), "w"), indent=2)
    json.dump(report, open(os.path.join(args.out, "build_report.json"), "w"), indent=2)
    print(json.dumps(stats))
    print(json.dumps({k: v for k, v in report.items() if not isinstance(v, list) or len(v) <= 10}))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pairs")
    s.add_argument("export_dir")
    s.add_argument("--out", default="data/private/pairs")
    s.add_argument("--self", default=SELF_DEFAULT)
    s.add_argument("--blocked-file", default=None, help="extra blocked hashes (dry runs)")
    s.add_argument("--exclude-file", default=None, help="conversation ids to exclude")
    s.set_defaults(fn=cmd_pairs)
    s = sub.add_parser("xarchive")
    s.add_argument("archive_dir")
    s.add_argument("--out", default="data/private/x")
    s.add_argument("--blocked-file", default=None)
    s.set_defaults(fn=cmd_xarchive)
    s = sub.add_parser("post-template")
    s.add_argument("--corpus", default="corpus/final")
    s.add_argument("--x-dir", default=None)
    s.add_argument("--out", default="data/private/post_prompts.csv")
    s.set_defaults(fn=cmd_post_template)
    s = sub.add_parser("build")
    s.add_argument("--corpus", default="corpus/final")
    s.add_argument("--marks", required=True, help="seed_marks.json from seed_review.py parse")
    s.add_argument("--pairs", default="data/private/pairs")
    s.add_argument("--post-prompts", default="data/private/post_prompts.csv")
    s.add_argument("--heldout", default="data/private/heldout.txt", help="extra held-out ids")
    s.add_argument("--blocked-file", default=None)
    s.add_argument("--out", default="data/private/dataset")
    s.set_defaults(fn=cmd_build)
    args = p.parse_args()
    args.fn(args)


main()
