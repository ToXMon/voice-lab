"""Shared prompt assembly: one chat format for training and inference.

The system prompt is style brief (prep/style_brief.md) + facts card (private,
filled copy lives outside this repo) + optional approved few-shot samples.
Rows carry task/target only; the chat wrapping happens here, identically for
train_lora.py and the eval scripts, so training and inference never diverge.
"""
import glob
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STYLE_BRIEF = os.path.join(HERE, "style_brief.md")
FACTS_TEMPLATE = os.path.join(HERE, "facts_card.template.md")
DEFAULT_FACTS = os.path.join("data", "private", "facts_card.md")
DEFAULT_FEWSHOT = os.path.join("data", "private", "fewshot.txt")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().strip()


def load_facts(facts_path=None):
    path = facts_path or DEFAULT_FACTS
    if os.path.exists(path):
        return read(path)
    return None


def load_fewshot(fewshot_file=None, corpus_dir="corpus/final", limit=3):
    """Approved sample ids (one per line) resolved against corpus/final, or
    against the fewshot dir itself for private copies. First `limit` lines."""
    path = fewshot_file or DEFAULT_FEWSHOT
    if not os.path.exists(path):
        return []
    ids = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            ids.append(line)
    out = []
    for fid in ids[:limit]:
        for base in (corpus_dir, os.path.dirname(path) or "."):
            hits = sorted(glob.glob(os.path.join(base, f"*{fid}*.md")))
            if hits:
                out.append(read(hits[0]))
                break
    return out


def build_system(style_path=STYLE_BRIEF, facts_path=None, fewshot_file=None,
                 corpus_dir="corpus/final"):
    parts = [read(style_path)]
    facts = load_facts(facts_path)
    if facts:
        parts.append(
            "Background facts about Tolu. Use one only where it genuinely fits; "
            "never invent a fact, a story, or a number:\n" + facts)
    shots = load_fewshot(fewshot_file, corpus_dir=corpus_dir)
    if shots:
        parts.append(
            "Approved samples of Tolu's writing (style anchors only; never quote "
            "them back verbatim):\n" + "\n---\n".join(shots))
    return "\n\n".join(parts)


def messages_for(task, system):
    return [{"role": "system", "content": system},
            {"role": "user", "content": task}]


def messages_for_target(task, target, system):
    return messages_for(task, system) + [{"role": "assistant", "content": target}]
