#!/usr/bin/env python3
"""Drafting step (v2): an open-licensed model writes posts and replies ONLY
from Tolu's recorded interview answers and the approved (K/E) seed material.

The output is a private drafts dir for K/E/X review (seed_review.py --dir
<path>); nothing here is training data until Tolu marks it. Drafting never
sends Tolu's private answers to an outside provider: it runs on a local or
self-hosted open model.

--mock writes placeholder drafts so the whole review flow can be dry-run
without a model or GPU.
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from prep.prompting import build_system  # noqa: E402


def read_interview(path):
    """Split an interview-answers markdown file into (question, answer) blocks."""
    text = open(path, encoding="utf-8").read()
    blocks = re.split(r"^## ", text, flags=re.M)[1:]
    out = []
    for b in blocks:
        lines = b.strip().splitlines()
        if not lines:
            continue
        head = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        if body:
            out.append((head, body))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--interview", required=True, help="interview answers markdown (private)")
    p.add_argument("--marks", required=True, help="seed_marks.json (K/E pieces are the anchors)")
    p.add_argument("--corpus", default="corpus/final")
    p.add_argument("--topics", required=True, help="one post topic per line")
    p.add_argument("--replies", required=True, help="one reply scenario per line: AUDIENCE :: situation")
    p.add_argument("--out", default="data/private/drafts")
    p.add_argument("--model", default="unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
    p.add_argument("--facts", default="data/private/facts_card.md")
    p.add_argument("--mock", action="store_true", help="write placeholders, no model")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    system = build_system(facts_path=a.facts)
    marks = json.load(open(a.marks, encoding="utf-8"))
    anchors = []
    for stem, info in marks.items():
        if info.get("mark") in ("K", "E"):
            hits = sorted(glob.glob(os.path.join(a.corpus, stem + "*.md")))
            if hits:
                anchors.append((open(hits[0], encoding="utf-8").read().strip(),
                                info.get("edited") or None))
    qa = read_interview(a.interview)
    topics = [l.strip() for l in open(a.topics, encoding="utf-8") if l.strip()]
    replies = [l.strip() for l in open(a.replies, encoding="utf-8") if l.strip()]

    def anchor_block():
        return "\n---\n".join(ed or t for t, ed in anchors[:2])

    def post_prompt(topic):
        return (f"Write a LinkedIn post in Tolu's voice about: {topic}\n"
                "Use ONLY the facts, opinions and stories in the interview answers "
                "and the approved samples. If a fact or number is not there, leave "
                "it out. Never invent. Short sentences. One idea.\n\n"
                f"Interview answers:\n{qa_block()}\n\nApproved samples:\n{anchor_block()}")

    def qa_block():
        return "\n".join(f"Q: {q}\nA: {ans}" for q, ans in qa[:8]) or "(interview answers pending)"

    def reply_prompt(scenario):
        audience, _, situation = scenario.partition("::")
        return (f"Write a public reply in Tolu's voice.\nAudience: {audience.strip()}\n"
                f"Situation: {situation.strip()}\n"
                "Use ONLY the interview answers and approved samples. Never invent "
                "facts or numbers. One message, no threads.\n\n"
                f"Interview answers:\n{qa_block()}\n\nApproved samples:\n{anchor_block()}")

    n = 0
    for i, topic in enumerate(topics, 1):
        task = post_prompt(topic)
        body = mock_body(topic) if a.mock else run_model(a, task, system)
        n += 1
        write_draft(os.path.join(a.out, f"draft-post-{i:03d}.md"), "post", topic, body, a.mock)
    for i, scenario in enumerate(replies, 1):
        task = reply_prompt(scenario)
        body = mock_body(scenario) if a.mock else run_model(a, task, system)
        n += 1
        write_draft(os.path.join(a.out, f"draft-reply-{i:03d}.md"), "reply", scenario, body, a.mock)
    print(f"drafted {n} pieces -> {a.out} (next: seed_review.py --dir {a.out})")


def run_model(a, task, system):
    from prep.generate_utils import load_model, generate
    model, tok = load_model(a.model)
    return generate(model, tok, task, system, max_new_tokens=280, temperature=0.8)


def mock_body(topic):
    return (f"[DRY-RUN PLACEHOLDER — not Tolu's voice, structure only]\n\n"
            f"A three-sentence post about: {topic}.\n"
            "One number from the interview answers. One concrete next step.")


def write_draft(path, kind, source, body, mock):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"# {os.path.basename(path)} ({kind})\n")
        fh.write(f"from: {source}\n")
        if mock:
            fh.write("status: DRY-RUN\n")
        fh.write("\n" + body + "\n")


main()
