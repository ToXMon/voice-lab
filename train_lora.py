"""SFT / DPO LoRA training with unsloth, with receipts as first-class output.

Receipts (receipts/run.json + receipts/loss_curve.png) are data and rendered
charts, never screenshots. Checkpoints save every 100 steps for spot-preemption
resume (--adapter <checkpoint-dir>).
"""
import argparse, json, os, platform, time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from unsloth import FastLanguageModel


def load_rows(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["sft", "dpo"], required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--base", default="unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
    p.add_argument("--adapter", default=None, help="resume from a previous adapter/checkpoint dir")
    p.add_argument("--out", default="out/voice")
    p.add_argument("--receipts", default="receipts")
    p.add_argument("--epochs", type=float, default=3.0)
    a = p.parse_args()

    t0 = time.time()
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=a.adapter or a.base, max_seq_length=2048, load_in_4bit=True)
    model = FastLanguageModel.get_peft_model(
        model, r=16, lora_alpha=16, lora_dropout=0, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        use_gradient_checkpointing="unsloth")
    rows = load_rows(a.data)
    print(f"{a.stage}: {len(rows)} rows", flush=True)

    if a.stage == "sft":
        from datasets import Dataset
        from trl import SFTTrainer, SFTConfig

        def to_text(r):
            msgs = [{"role": "system", "content": r.get("system") or open("prep/style_rubric_system.txt").read().strip()},
                    {"role": "user", "content": r["input"]},
                    {"role": "assistant", "content": r["output"]}]
            return tokenizer.apply_chat_template(msgs, tokenize=False)
        ds = Dataset.from_list([{"text": to_text(r)} for r in rows])
        trainer = SFTTrainer(model=model, tokenizer=tokenizer, train_dataset=ds,
            args=SFTConfig(dataset_text_field="text", per_device_train_batch_size=2,
                           gradient_accumulation_steps=4, num_train_epochs=a.epochs,
                           learning_rate=2e-4, warmup_ratio=0.05, logging_steps=5,
                           save_strategy="steps", save_steps=100, save_total_limit=2,
                           output_dir=f"{a.out}/sft"))
        trainer.train(); trainer.save_model(f"{a.out}/sft")
    else:
        from datasets import Dataset
        from trl import DPOTrainer, DPOConfig
        ds = Dataset.from_list([{"prompt": r["prompt"], "chosen": r["chosen"], "rejected": r["rejected"]} for r in rows])
        trainer = DPOTrainer(model=model, tokenizer=tokenizer, train_dataset=ds,
            args=DPOConfig(per_device_train_batch_size=1, gradient_accumulation_steps=8,
                           num_train_epochs=a.epochs, learning_rate=5e-6, logging_steps=5,
                           save_strategy="steps", save_steps=100, save_total_limit=2,
                           output_dir=f"{a.out}/dpo"))
        trainer.train(); trainer.save_model(f"{a.out}/dpo")

    os.makedirs(a.receipts, exist_ok=True)
    log = trainer.state.log_history
    json.dump(log, open(f"{a.receipts}/{a.stage}_log_history.json", "w"))
    losses = [(h["step"], h["loss"]) for h in log if h.get("loss") is not None]
    if losses:
        xs, ys = zip(*losses)
        fig, ax = plt.subplots(figsize=(8, 4), dpi=160)
        ax.plot(xs, ys, color="#7c3aed", linewidth=2)
        ax.set_title(f"{a.stage.upper()} training loss"); ax.set_xlabel("step"); ax.set_ylabel("loss")
        fig.tight_layout(); fig.savefig(f"{a.receipts}/{a.stage}_loss_curve.png"); plt.close(fig)
    receipt = {
        "stage": a.stage, "base": a.base, "adapter_in": a.adapter,
        "epochs": a.epochs, "rows": len(rows),
        "device": __import__("torch").cuda.get_device_name(0) if __import__("torch").cuda.is_available() else "cpu",
        "python": platform.python_version(),
        "duration_min": round((time.time() - t0) / 60, 1),
        "final_loss": losses[-1][1] if losses else None,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    json.dump(receipt, open(f"{a.receipts}/{a.stage}_run.json", "w"), indent=2)
    print(f"done: {a.stage} in {receipt['duration_min']} min, final loss {receipt['final_loss']}", flush=True)


main()
