"""Turn a run into receipts and visual artifacts. NO screenshots: the receipt is
data (trainer_state, lease events, cost), the artifacts are rendered charts and
written image-generation prompts."""
import argparse, json, os, platform, time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="receipts")
    p.add_argument("--run-dir", default="out/voice")
    p.add_argument("--rate-usd-hr", type=float, default=float(os.environ.get("GPU_RATE_USD_HR", 0.40)))
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)

    receipt = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": {"machine": platform.machine(), "python": platform.python_version()},
        "gpu": os.environ.get("GPU_NAME", "unlisted"),
        "aksh": {"dseq": os.environ.get("AKASH_DSEQ"), "provider": os.environ.get("AKASH_PROVIDER"),
                 "lease_id": os.environ.get("AKASH_LEASE")},
        "spend": {"rate_usd_hr": a.rate_usd_hr, "hours": None, "usd": None,
                  "note": "hours filled by the driving agent from lease start/close timestamps"},
    }
    stages = {}
    for stage in ("sft", "dpo"):
        path = os.path.join(a.run_dir, f"{stage}_log_history.json")
        if os.path.exists(path):
            log = json.load(open(path))
            losses = [(h.get("step"), h.get("loss")) for h in log if h.get("loss") is not None]
            if losses:
                stages[stage] = {"steps": losses[-1][0], "final_loss": losses[-1][1], "points": len(losses)}
                xs, ys = zip(*losses)
                fig, ax = plt.subplots(figsize=(8, 4), dpi=160)
                ax.plot(xs, ys, color="#7c3aed", linewidth=2)
                ax.set_title(f"{stage.upper()} training loss")
                ax.set_xlabel("step"); ax.set_ylabel("loss")
                fig.tight_layout()
                fig.savefig(os.path.join(a.out, f"{stage}_loss.png"))
                plt.close(fig)
    receipt["stages"] = stages
    json.dump(receipt, open(os.path.join(a.out, "run.json"), "w"), indent=2)

    lines = ["# Run receipts", "", f"generated {receipt['generated_at']}"]
    for s, v in stages.items():
        lines.append(f"- {s}: {v['steps']} steps, final loss {v['final_loss']:.4f}, chart receipts/{s}_loss.png")
    lines += ["", "Fill spend.hours and spend.usd from the lease events before publishing.", ""]
    open(os.path.join(a.out, "receipts.md"), "w").write("\n".join(lines))

    prompts = [
        "Wide dark abstract illustration: one small bright node (labeled with a plain wordmark, no readable text) splitting into many connected threads, violet on near-black, film grain, 16:9",
        "A photorealistic worn notebook on a cluttered desk, one page of dense handwritten notes, single warm desk lamp in a dark room, shot on 35mm, eye level, background kept alive and out of focus",
        "Two mail envelopes on a wooden desk, one handwritten and worn, one laser-printed and sterile, single window light, muted palette, shot on 85mm, shallow depth of field, ends mid-life with a hand entering frame",
    ]
    open(os.path.join(a.out, "artifact_prompts.txt"), "w").write("\n\n".join(prompts) + "\n")
    print("receipts written to", a.out)

main()
