"""SFT LoRA training with unsloth (v2: SFT only, one chat format).

v2 changes: no DPO stage. Training rows carry {"task","target"}; the chat
format is assembled by prep/prompting.py (style brief + facts card + approved
few-shot), the same assembly the eval scripts use, so training and inference
never diverge. 10% validation split (or --val), checkpoints kept for
comparison (no save_total_limit). v1 fixes carried in: processing_class=
tokenizer in the trainer; return_dict=False in every apply_chat_template call
that returns tensors.

SPEND RULE: any run needs Tolu's approval first; expected under $1, cap $2.
The trainer refuses to start without that approval on the command line.
"""
import argparse
import json
import os
import platform
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from unsloth import FastLanguageModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep.prompting import build_system, load_fewshot  # noqa: E402


def load_rows(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", required=True, help="dataset/sft_train.jsonl (private)")
    p.add_argument("--val", default=None, help="dataset/sft_val.jsonl; default: 10% split of --data")
    p.add_argument("--facts", default="data/private/facts_card.md")
    p.add_argument("--fewshot", default=None, help="data/private/fewshot.txt (approved sample ids)")
    p.add_argument("--base", default="unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
    p.add_argument("--adapter", default=None, help="resume from a checkpoint dir")
    p.add_argument("--out", default="out/voice/sft")
    p.add_argument("--receipts", default="receipts")
    p.add_argument("--epochs", type=float, default=3.0)
    p.add_argument("--approved", action="store_true",
                   help="Tolu approved this run (expected under $1, cap $2)")
    a = p.parse_args()

    if not (a.approved or os.environ.get("TRAIN_APPROVED") == "1"):
        print("REFUSING TO RUN: training costs money. Tolu must approve first "
              "(expected under $1, cap $2). Pass --approved or TRAIN_APPROVED=1.")
        sys.exit(2)

    t0 = time.time()
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=a.adapter or a.base, max_seq_length=2048, load_in_4bit=True)
    model = FastLanguageModel.get_peft_model(
        model, r=16, lora_alpha=16, lora_dropout=0, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
        use_gradient_checkpointing="unsloth")
    rows = load_rows(a.data)
    system = build_system(facts_path=a.facts, fewshot_file=a.fewshot)

    def to_text(r):
        msgs = [{"role": "system", "content": system},
                {"role": "user", "content": r["task"]},
                {"role": "assistant", "content": r["target"]}]
        return tokenizer.apply_chat_template(msgs, tokenize=False)

    from datasets import Dataset
    ds = Dataset.from_list([{"text": to_text(r)} for r in rows])
    val = None
    if a.val and os.path.exists(a.val):
        val = Dataset.from_list([{"text": to_text(r)} for r in load_rows(a.val)])
    else:
        ds = ds.train_test_split(test_size=0.1, seed=42)
        val = ds["test"]
        ds = ds["train"]
    print(f"sft: {len(ds)} train / {len(val)} val rows", flush=True)

    from trl import SFTTrainer, SFTConfig
    # processing_class (NOT the removed tokenizer= kwarg) — v1 fix, never pushed
    trainer = SFTTrainer(model=model, processing_class=tokenizer, train_dataset=ds,
        eval_dataset=val,
        args=SFTConfig(dataset_text_field="text", per_device_train_batch_size=2,
                       gradient_accumulation_steps=4, num_train_epochs=a.epochs,
                       learning_rate=2e-4, warmup_ratio=0.05, logging_steps=5,
                       eval_strategy="steps", eval_steps=100,
                       save_strategy="steps", save_steps=100,
                       output_dir=a.out))
    trainer.train()
    trainer.save_model(a.out)

    os.makedirs(a.receipts, exist_ok=True)
    log = trainer.state.log_history
    json.dump(log, open(f"{a.receipts}/sft_log_history.json", "w"))
    losses = [(h["step"], h["loss"]) for h in log if h.get("loss") is not None]
    evals = [(h["step"], h["eval_loss"]) for h in log if h.get("eval_loss") is not None]
    if losses:
        xs, ys = zip(*losses)
        fig, ax = plt.subplots(figsize=(8, 4), dpi=160)
        ax.plot(xs, ys, color="#7c3aed", linewidth=2, label="train")
        if evals:
            xe, ye = zip(*evals)
            ax.plot(xe, ye, color="#0ea5e9", linewidth=2, label="val")
        ax.set_title("SFT training loss"); ax.set_xlabel("step"); ax.set_ylabel("loss")
        ax.legend(); fig.tight_layout()
        fig.savefig(f"{a.receipts}/sft_loss_curve.png"); plt.close(fig)
    receipt = {
        "stage": "sft", "base": a.base, "adapter_in": a.adapter,
        "epochs": a.epochs, "rows": len(ds), "val_rows": len(val),
        "device": __import__("torch").cuda.get_device_name(0) if __import__("torch").cuda.is_available() else "cpu",
        "python": platform.python_version(),
        "duration_min": round((time.time() - t0) / 60, 1),
        "final_loss": losses[-1][1] if losses else None,
        "final_eval_loss": evals[-1][1] if evals else None,
        "approved_by_tolu": True,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    json.dump(receipt, open(f"{a.receipts}/sft_run.json", "w"), indent=2)
    print(f"done: sft in {receipt['duration_min']} min, final loss {receipt['final_loss']}", flush=True)


main()
