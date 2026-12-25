"""Corpus ingest for the voice LoRA. Subcommands:
  linkedin  <export_dir>   LinkedIn export CSVs (Messages / Shares)
  xarchive  <archive_dir>  an unzipped X archive (tweets.js or data/tweet.js)
  github    [--repos ...]  ToxMon repos: READMEs, docs, commit messages
  build     <corpus dir>   dedupe, filter, zip, manifest
All output lands in corpus/final/*.md; one file, one piece of writing.
"""
import argparse, glob, hashlib, json, os, re, subprocess, sys, zipfile

MIN_WORDS = 40

def clean(t):
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

def save(out_dir, name, text, stats):
    text = clean(text)
    if len(text.split()) < MIN_WORDS:
        return
    h = hashlib.sha1(text.encode()).hexdigest()[:10]
    key = f"{name}-{h}.md"
    if key in stats:
        return
    stats[key] = len(text.split())
    open(os.path.join(out_dir, key), "w", encoding="utf-8").write(text + "\n")

def cmd_linkedin(args):
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    stats = {}
    self_name = args.self
    for csv_path in glob.glob(os.path.join(args.export_dir, "**", "*.csv"), recursive=True):
        base = os.path.basename(csv_path).lower()
        try:
            import csv
            with open(csv_path, encoding="utf-8-sig", errors="replace") as fh:
                rows = list(csv.DictReader(fh))
        except Exception as e:
            print("skip", csv_path, e); continue
        if not rows: continue
        cols = {c.lower(): c for c in rows[0]}
        if "from" in cols and "content" in cols:  # Messages.csv: keep what YOU sent
            n = 0
            for i, r in enumerate(rows):
                if r.get(cols["from"], "").strip() == self_name:
                    save(out_dir, "li-msg", r[cols["content"]], stats); n += 1
            print(csv_path, "self messages kept:", n)
        elif any(k in base for k in ("share", "post")) and any("content" in c or "commentary" in c for c in cols):
            content_col = next((cols[c] for c in cols if "commentary" in c or "content" in c), None)
            for r in rows:
                if content_col and r.get(content_col):
                    save(out_dir, "li-post", r[content_col], stats)
            print(csv_path, "posts:", len(rows))
    print("linkedin files written:", len(stats))

def cmd_xarchive(args):
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    stats = {}
    paths = [os.path.join(args.archive_dir, "tweet.js"), os.path.join(args.archive_dir, "data", "tweet.js")]
    for path in [p for p in paths if os.path.exists(p)]:
        raw = open(path, encoding="utf-8", errors="replace").read()
        raw = raw[raw.index("=") + 1:].strip()  # strip window.YTD.tweets.part0 =
        data = json.loads(raw)
        kept = 0
        for item in data:
            tw = item.get("tweet", item)
            text = tw.get("full_text") or tw.get("text") or ""
            if not text or text.upper().startswith("RT @"):
                continue
            save(out_dir, "x", text, stats)
            kept += 1
        print(path, "kept:", kept)
    print("x files written:", len(stats))

def cmd_github(args):
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    stats = {}
    if args.repos:
        repos = args.repos
    else:
        repos = json.loads(subprocess.check_output(
            ["gh", "repo", "list", "ToXMon", "--limit", "100", "--json", "name", "--jq",
             '[.[] | select(.name != "voice-lab") | .name]'], text=True))
    tmp = os.path.join(os.path.dirname(out_dir), "_repos")
    os.makedirs(tmp, exist_ok=True)
    for repo in repos:
        dest = os.path.join(tmp, repo)
        if not os.path.isdir(dest):
            r = subprocess.run(["gh", "repo", "clone", f"ToXMon/{repo}", dest, "--", "--depth", "1"],
                               capture_output=True, text=True)
            if r.returncode != 0:
                print("clone failed", repo); continue
        kept = 0
        for root, dirs, files in os.walk(dest):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "dist", "build", ".next", "vendor")]
            for f in files:
                if f.endswith(".md") and f.lower() not in ("license.md",):
                    path = os.path.join(root, f)
                    text = open(path, encoding="utf-8", errors="replace").read()
                    if len(text.split()) >= MIN_WORDS:
                        save(out_dir, f"gh-{repo}", text, stats); kept += 1
        try:
            log = subprocess.check_output(
                ["git", "-C", dest, "log", "--format=%s%n%b", "-n", "200"], text=True, stderr=subprocess.DEVNULL)
            for line in [l for l in log.splitlines() if len(l.split()) >= 15][:200]:
                save(out_dir, f"gh-{repo}-commit", line, stats)
        except Exception:
            pass
        print(repo, "md kept:", kept)
    print("github files written:", len(stats))

def cmd_build(args):
    out_dir = os.path.join(args.corpus, "final")
    files = sorted(glob.glob(os.path.join(out_dir, "*.md")))
    total = 0
    manifest = []
    for f in files:
        words = len(open(f, encoding="utf-8", errors="replace").read().split())
        total += words
        manifest.append({"file": os.path.basename(f), "words": words})
    json.dump({"files": len(files), "words": total}, open(os.path.join(args.corpus, "stats.json"), "w"), indent=2)
    with open(os.path.join(args.corpus, "MANIFEST.json"), "w") as fh:
        json.dump(manifest, fh, indent=2)
    zpath = args.zip or os.path.join(os.path.dirname(args.corpus.rstrip("/")), "corpus.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, os.path.join("corpus/final", os.path.basename(f)))
    print(f"corpus: {len(files)} files, {total} words -> {zpath}")

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("linkedin"); s.add_argument("export_dir"); s.add_argument("--out", default="corpus/final"); s.add_argument("--self", default="Tolu Shekoni")
    s.set_defaults(fn=cmd_linkedin)
    s = sub.add_parser("xarchive"); s.add_argument("archive_dir"); s.add_argument("--out", default="corpus/final")
    s.set_defaults(fn=cmd_xarchive)
    s = sub.add_parser("github"); s.add_argument("--repos", nargs="*"); s.add_argument("--out", default="corpus/final")
    s.set_defaults(fn=cmd_github)
    s = sub.add_parser("build"); s.add_argument("corpus"); s.add_argument("--zip")
    s.set_defaults(fn=cmd_build)
    args = p.parse_args()
    args.fn(args)

main()
