"""Generate DPO 'rejected' texts: the BASE model (no adapter) rewrites the same
prompts from the SFT set. Your version is chosen; the base's is rejected.
Runs on the training box itself, before the DPO stage."""
import argparse, json, os
import torch
from unsloth import FastLanguageModel

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/sft.jsonl")
    p.add_argument("--out", default="data/dpo.jsonl")
    p.add_argument("--base", default="unsloth/Qwen3-4B-Instruct-unsloth-bnb-4bit")
    p.add_argument("--n", type=int, default=120)
    a = p.parse_args()

    rows = [json.loads(l) for l in open(a.data, encoding="utf-8") if l.strip()][: a.n]
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=a.base, max_seq_length=2048, load_in_4bit=True,
        token=os.environ.get("HF_TOKEN"))
    FastLanguageModel.for_inference(model)
    out = []
    for r in rows:
        msgs = [{"role": "system", "content": r.get("system", "You are a helpful assistant.")},
                {"role": "user", "content": r["input"]}]
        ids = tokenizer.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to(model.device)
        with torch.no_grad():
            gen = model.generate(input_ids=ids, max_new_tokens=300, temperature=0.8, do_sample=True)
        rejected = tokenizer.decode(gen[0][ids.shape[1]:], skip_special_tokens=True).strip()
        if rejected:
            out.append({"prompt": r["input"], "chosen": r["output"], "rejected": rejected})
        print(f"{len(out)}/{len(rows)}", flush=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    print(f"wrote {len(out)} dpo pairs to {a.out}")

main()
