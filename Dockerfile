# voice-lab: unsloth LoRA fine-tuning image, built for an Akash RTX 4090 lease.
# Published to ghcr.io/toxmon/voice-lab:latest by the GitHub Actions workflow.
FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-devel

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TORCH_HOME=/work/cache \
    HF_HOME=/work/cache/hf

RUN pip install --upgrade pip \
 && pip install unsloth datasets trl accelerate bitsandbytes peft matplotlib

WORKDIR /work
COPY . /work/voice-lab
RUN chmod +x /work/voice-lab/entrypoint.sh

# RUN_PIPELINE=1 runs the whole SFT+DPO+receipts pipeline on start.
# Without it the container idles so the driving agent can shell in (lease-shell).
ENTRYPOINT ["/work/voice-lab/entrypoint.sh"]
