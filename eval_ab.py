"""Blind A/B eval (timour's mistake #4): tuned adapter vs base, shuffled.
Reads eval/prompts.txt (one prompt per line) and writes eval/ab_sheet.md plus
eval/key.json so Tolu can judge without knowing which is which."""
import argparse, json, random
import torch
from unsloth import FastLanguageModel

p = argparse.ArgumentParser()
p.add_argument("--adapter", default="out/voice/dpo")
p.add_argument("--base", default="unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
p.add_argument("--prompts", default="eval/prompts.txt")
p.add_argument("--out", default="eval")
a = p.parse_args()

prompts = [l.strip() for l in open(a.prompts, encoding="utf-8") if l.strip()]
import os; os.makedirs(a.out, exist_ok=True)

def gen(model, tokenizer, prompt):
    msgs = [{"role": "system", "content": open("prep/style_rubric_system.txt").read().strip()},
            {"role": "user", "content": prompt}]
    ids = tokenizer.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to(model.device)
    with torch.no_grad():
        g = model.generate(input_ids=ids, max_new_tokens=200, temperature=0.7, do_sample=True)
    return tokenizer.decode(g[0][ids.shape[1]:], skip_special_tokens=True).strip()

pairs = []
for label, name in ((a.adapter, "tuned"), (None, "base")):
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=label or a.base, max_seq_length=1024, load_in_4bit=True,
        adapter_name=label or None)
    FastLanguageModel.for_inference(model)
    for pr in prompts:
        pairs.append({"prompt": pr, "who": name, "text": gen(model, tokenizer, pr)})
        print(f"{name}: {pr[:40]}...", flush=True)
    del model
    torch.cuda.empty_cache()

random.seed(7)
random.shuffle(pairs)
lines = ["# Blind A/B sheet", "", "For each block pick the one that sounds like Tolu. Key in eval/key.json (do not peek).", ""]
key = []
for i in range(0, len(pairs), 2):
    a1, b1 = pairs[i], pairs[i + 1]
    block = i // 2
    lines += [f"## Block {block} — prompt: {a1['prompt']}", "", f"**A**\n\n{a1['text']}", "", f"**B**\n\n{b1['text']}", ""]
    key.append({"block": block, "prompt": a1["prompt"], "A": a1["who"], "B": b1["who"]})
open(f"{a.out}/ab_sheet.md", "w", encoding="utf-8").write("\n".join(lines))
json.dump(key, open(f"{a.out}/key.json", "w"), indent=2)
print(f"eval written: {len(key)} blocks")
