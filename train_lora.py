"""SFT then DPO LoRA training with unsloth, receipt-friendly.

Env: HF_TOKEN optional (the default base is ungated). Checkpoints save every
100 steps so an Akash spot preemption resumes with --adapter.
"""
import argparse, json, os, time

from unsloth import FastLanguageModel

DEFAULT_SYSTEM = open('prep/style_system_prompt.txt').read().strip()


def load_rows(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["sft", "dpo"], required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--base", default="unsloth/Qwen3-4B-Instruct-unsloth-bnb-4bit")
    p.add_argument("--adapter", default=None, help="SFT adapter dir to resume from (dpo stage)")
    p.add_argument("--out", default="out/voice")
    p.add_argument("--epochs", type=float, default=3.0)
    p.add_argument("--max_seq_len", type=int, default=2048)
    a = p.parse_args()

    t0 = time.time()
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=a.adapter or a.base,
        max_seq_length=a.max_seq_len,
        load_in_4bit=True,
        token=os.environ.get("HF_TOKEN"),
    )
    model = FastLanguageModel.get_peft_model(
        model,
        r=16,
        lora_alpha=16,
        lora_dropout=0,
        bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        use_gradient_checkpointing="unsloth",
    )
    rows = load_rows(a.data)
    print(f"{a.stage}: {len(rows)} rows")

    if a.stage == "sft":
        from datasets import Dataset
        from trl import SFTTrainer, SFTConfig

        def to_text(r):
            msgs = [
                {"role": "system", "content": r.get("system", DEFAULT_SYSTEM)},
                {"role": "user", "content": r["input"]},
                {"role": "assistant", "content": r["output"]},
            ]
            return tokenizer.apply_chat_template(msgs, tokenize=False)
        ds = Dataset.from_list([{"text": to_text(r)} for r in rows])
        trainer = SFTTrainer(
            model=model, tokenizer=tokenizer, train_dataset=ds,
            args=SFTConfig(dataset_text_field="text", per_device_train_batch_size=2,
                           gradient_accumulation_steps=4, num_train_epochs=a.epochs,
                           learning_rate=2e-4, warmup_ratio=0.05, logging_steps=5,
                           save_strategy="steps", save_steps=100, save_total_limit=2,
                           output_dir=f"{a.out}/sft"))
        trainer.train()
        trainer.save_model(f"{a.out}/sft")
        log = trainer.state.log_history
    else:
        from datasets import Dataset
        from trl import DPOTrainer, DPOConfig

        ds = Dataset.from_list([
            {"prompt": r["prompt"], "chosen": r["chosen"], "rejected": r["rejected"]} for r in rows
        ])
        trainer = DPOTrainer(
            model=model, tokenizer=tokenizer, train_dataset=ds,
            args=DPOConfig(per_device_train_batch_size=1, gradient_accumulation_steps=8,
                           num_train_epochs=a.epochs, learning_rate=5e-6, logging_steps=5,
                           save_strategy="steps", save_steps=100, save_total_limit=2,
                           output_dir=f"{a.out}/dpo"))
        trainer.train()
        trainer.save_model(f"{a.out}/dpo")
        log = trainer.state.log_history

    with open(f"{a.out}/{a.stage}_log_history.json", "w") as fh:
        json.dump(log, fh)
    print(f"stage {a.stage} done in {(time.time()-t0)/60:.1f} min, saved under {a.out}")


main()
