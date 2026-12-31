---
name: qwen-demo
description: Prepare a Hugging Face transformers + accelerate environment for running Qwen2-class models on a Jetson, with an explicit CUDA check before loading weights.
---

# Qwen2 Inference Environment on Jetson

The usual failure is not the install but a CPU-only torch already present, which silently makes the model unusable.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Install the inference stack

```bash
pip3 install transformers accelerate
python3 -c 'from transformers import AutoModelForCausalLM; print("transformers ready")'
```

Expected: `transformers ready`.

## Phase 2 — Confirm CUDA is actually usable before downloading weights

```bash
python3 -c 'import torch; print(torch.cuda.is_available(), torch.__version__)'
df -h / 
```

Expected: `True`. If it prints `False`, install the NVIDIA JetPack torch wheel first (see the torch-install skill).

## Verify

```bash
python3 -c 'import transformers, accelerate, torch; assert torch.cuda.is_available(); print("[OK]", transformers.__version__)'
```

Expected: Imports succeed **and** `torch.cuda.is_available()` is `True`.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `torch.cuda.is_available()` is `False` | CPU-only torch from PyPI | Install the NVIDIA JetPack wheel — see `torch-install` |
| OOM while loading weights | Model too large for unified memory | Use a smaller/quantized checkpoint (GPTQ/AWQ/GGUF) or raise swap |
| Download stalls | Hugging Face unreachable in CN | `export HF_ENDPOINT=https://hf-mirror.com` before downloading |
