# voice-lab training image, built+pushed to ghcr.io/toxmon/voice-lab:latest by CI.
FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-devel
RUN pip install --no-cache-dir unsloth datasets trl accelerate bitsandbytes peft matplotlib
WORKDIR /app
COPY . /app
ENV PYTHONUNBUFFERED=1
# Default run: SFT on the corpus already mounted at /app/corpus/dataset/sft.jsonl
# Override via command args in the SDL / lease-shell as needed.
ENTRYPOINT ["python", "train_lora.py"]
CMD ["--stage", "sft", "--data", "corpus/dataset/sft.jsonl", "--out", "out/voice"]
