"""Shared generation helpers for the eval scripts (base model + optional adapter)."""
import torch


def load_model(name, max_seq_length=2048):
    from unsloth import FastLanguageModel
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=name, max_seq_length=max_seq_length, load_in_4bit=True)
    FastLanguageModel.for_inference(model)
    return model, tokenizer


def generate(model, tokenizer, task, system, max_new_tokens=220, temperature=0.7):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": task}]
    # return_dict=False keeps the result a plain tensor (v1 bug fix)
    ids = tokenizer.apply_chat_template(
        msgs, add_generation_prompt=True, return_tensors="pt", return_dict=False
    ).to(model.device)
    with torch.no_grad():
        g = model.generate(input_ids=ids, max_new_tokens=max_new_tokens,
                           temperature=temperature, do_sample=True)
    return tokenizer.decode(g[0][ids.shape[1]:], skip_special_tokens=True).strip()
