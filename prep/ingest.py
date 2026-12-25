#!/usr/bin/env python3
"""Corpus ingest for the voice LoRA.

Subcommands:
  linkedin <export_dir>   LinkedIn export CSVs (messages.csv + Shares.csv)
  xarchive <archive_dir>  unzipped X archive (tweet.js or data/tweet.js)
  github [--repos ...]    ToXMon repos: markdown docs + commit messages
  workbooks <layer.md>    paraphrased workbook QA layer (see prep/workbooks)
  build <corpus_dir>      dedupe, filter, chunk, emit dataset/sft.jsonl + stats
"""
import argparse, csv, glob, hashlib, json, os, re, subprocess, sys, zipfile

MIN_WORDS = 40
MAX_WORDS = 500
COMMIT_MIN_WORDS = 8

def norm(t):
    return re.sub(r"\s+", " ", t).strip()

def save_text(out_dir, name, text, seen):
    t = norm(text)
    if len(t.split()) < MIN_WORDS:
        return 0
    h = hashlib.sha1(t.lower().encode()).hexdigest()[:12]
    if h in seen:
        return 0
    seen.add(h)
    open(os.path.join(out_dir, f"{name}-{h}.md"), "w", encoding="utf-8").write(t + "\n")
    return 1

def cmd_linkedin(args):
    out_dir = args.out; os.makedirs(out_dir, exist_ok=True)
    seen = set(); n_msg = n_post = 0
    for path in glob.glob(os.path.join(args.export_dir, "**", "messages.csv"), recursive=True):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for row in csv.DictReader(fh):
                frm = (row.get("FROM") or "").strip()
                body = (row.get("CONTENT") or "").strip()
                if frm == args.self and body:
                    n_msg += save_text(out_dir, "li-msg", body, seen)
    for path in glob.glob(os.path.join(args.export_dir, "**", "Shares.csv"), recursive=True):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for row in csv.DictReader(fh):
                body = (row.get("ShareCommentary") or row.get("SHARE COMMENTARY") or
                        next((v for k, v in row.items() if k and "comment" in k.lower()), "") or "").strip()
                if body:
                    n_post += save_text(out_dir, "li-post", body, seen)
    print(f"linkedin: kept {n_msg} sent messages, {n_post} posts")

def cmd_xarchive(args):
    out_dir = args.out; os.makedirs(out_dir, exist_ok=True)
    seen = set(); kept = 0
    candidates = [os.path.join(args.archive_dir, "tweet.js"),
                  os.path.join(args.archive_dir, "data", "tweet.js")]
    paths = [p for p in candidates if os.path.exists(p)]
    if not paths:
        print(f"no tweet.js found under {args.archive_dir} — unzip the X archive first"); sys.exit(1)
    for path in paths:
        raw = open(path, encoding="utf-8", errors="replace").read()
        raw = raw[raw.index("=") + 1:].strip()
        for item in json.loads(raw):
            tw = item.get("tweet", item)
            text = (tw.get("full_text") or tw.get("text") or "").strip()
            if not text or text.upper().startswith("RT @"):
                continue
            kept += save_text(out_dir, "x-post", text, seen)
    print(f"x archive: kept {kept} own posts (retweets dropped)")

def cmd_github(args):
    out_dir = args.out; os.makedirs(out_dir, exist_ok=True)
    seen = set(); files = 0; commits = 0
    repos = args.repos
    if not repos:
        listing = subprocess.check_output(
            ["gh", "repo", "list", args.owner, "--limit", "100", "--json", "name", "--jq",
             '[.[] | select(.name != "voice-lab" and .name != "media-director-skill" and .name != "voice-corpus") | .name]'],
            text=True)
        repos = [n for n in json.loads(listing)]
    tmp = args.workdir
    for repo in repos:
        dest = os.path.join(tmp, repo)
        if not os.path.isdir(dest):
            r = subprocess.run(["gh", "repo", "clone", f"{args.owner}/{repo}", dest, "--", "--depth", "1"],
                               capture_output=True, text=True)
            if r.returncode != 0:
                print(f"clone failed: {repo}"); continue
        for root, dirs, names in os.walk(dest):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "dist", "build", ".next", "vendor", "coverage")]
            for f in names:
                if f.endswith((".md", ".txt")) and f.lower() not in ("license.md", "license.txt"):
                    p = os.path.join(root, f)
                    files += save_text(out_dir, f"gh-{repo}", open(p, encoding="utf-8", errors="replace").read(), seen)
        try:
            log = subprocess.check_output(["git", "-C", dest, "log", "--format=%s%n%b"], text=True, stderr=subprocess.DEVNULL)
            for line in log.splitlines():
                if len(line.split()) >= COMMIT_MIN_WORDS:
                    commits += save_text(out_dir, f"gh-{repo}-commit", line, seen)
        except Exception:
            pass
        print(f"{repo}: done")
    print(f"github: kept {files} docs, {commits} commit messages")


def cmd_workbooks(args):
    """Workbook layer: QA pairs paraphrased in Tolu's voice from career/communication workbooks."""
    out_dir = args.out; os.makedirs(out_dir, exist_ok=True)
    seen = set(); n = 0
    text = open(args.layer, encoding="utf-8").read()
    blocks = re.split(r"\n## ", text)
    for block in blocks[1:]:
        title, _, body = block.partition("\n")
        if not body.strip():
            continue
        n += save_text(out_dir, "wb-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-"), body, seen)
    print(f"workbooks: kept {n} blocks from {args.layer}")

def cmd_build(args):
    files = sorted(glob.glob(os.path.join(args.corpus, "final", "*.md")))
    seen = set(); pieces = []; words_total = 0; by_src = {}
    for path in files:
        text = norm(open(path, encoding="utf-8", errors="replace").read())
        src = os.path.basename(path).split("-")[0]
        if not text:
            continue
        words = text.split()
        if len(words) > MAX_WORDS:
            step = 400
            for i in range(0, len(words), step):
                chunk = " ".join(words[i:i + step])
                if len(chunk.split()) >= MIN_WORDS:
                    pieces.append({"src": src, "file": os.path.basename(path), "text": chunk})
        else:
            pieces.append({"src": src, "file": os.path.basename(path), "text": text})
    # dedupe chunks
    deduped = []
    for pc in pieces:
        h = hashlib.sha1(pc["text"].lower().encode()).hexdigest()[:12]
        if h in seen:
            continue
        seen.add(h); deduped.append(pc)
        by_src[pc["src"]] = by_src.get(pc["src"], 0) + 1
        words_total += len(pc["text"].split())
    os.makedirs(os.path.join(args.corpus, "dataset"), exist_ok=True)
    with open(os.path.join(args.corpus, "dataset", "sft.jsonl"), "w", encoding="utf-8") as fh:
        for pc in deduped:
            topic = pc["text"][:80]
            instr = f"Write a short piece in your own voice about: {topic}"
            fh.write(json.dumps({"input": instr, "output": pc["text"],
                                 "src": pc["src"]}) + "\n")
    stats = {"pieces": len(deduped), "words": words_total, "by_source": by_src}
    json.dump(stats, open(os.path.join(args.corpus, "stats.json"), "w"), indent=2)
    print(json.dumps(stats))

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("linkedin"); s.add_argument("export_dir"); s.add_argument("--out", default="corpus/final"); s.add_argument("--self", default="Tolulope Shekoni"); s.set_defaults(fn=cmd_linkedin)
    s = sub.add_parser("xarchive"); s.add_argument("archive_dir"); s.add_argument("--out", default="corpus/final"); s.set_defaults(fn=cmd_xarchive)
    s = sub.add_parser("workbooks"); s.add_argument("layer"); s.add_argument("--out", default="corpus/final"); s.set_defaults(fn=cmd_workbooks)
    s = sub.add_parser("github"); s.add_argument("--repos", nargs="*"); s.add_argument("--owner", default="ToXMon"); s.add_argument("--out", default="corpus/final"); s.add_argument("--workdir", default="corpus/_repos"); s.set_defaults(fn=cmd_github)
    s = sub.add_parser("build"); s.add_argument("corpus"); s.set_defaults(fn=cmd_build)
    args = p.parse_args(); args.fn(args)

main()
