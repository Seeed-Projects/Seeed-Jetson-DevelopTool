---
name: swap-setup
description: Create, enable and persist an 8GB swap file so that larger models or builds do not OOM on a small-memory Jetson.
---

# Add an 8GB Swap File

Orin Nano 4/8GB runs out of unified memory on 7B-class models; swap turns a hard OOM kill into slow-but-finishing.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Create and enable the swap file

```bash
free -h
sudo fallocate -l 8G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

Expected: `mkswap` reports a swap area; `swapon` returns without error.

## Phase 2 — Persist it across reboots

```bash
grep -q '/swapfile' /etc/fstab || echo '/swapfile swap swap defaults 0 0' | sudo tee -a /etc/fstab
free -h
```

Expected: `free -h` shows ~8Gi of swap.

## Verify

```bash
swapon --show | grep -q '/swapfile' && echo '[OK] swap active'
free -h | grep -i swap
```

Expected: `swapon --show` lists `/swapfile` with ~8G, and `/etc/fstab` contains the entry.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `fallocate` fails | Filesystem does not support it | `sudo dd if=/dev/zero of=/swapfile bs=1M count=8192 status=progress` |
| `swapon: /swapfile: already in use` | Swap already enabled | Nothing to do — verify and continue |
| Swap full and system sluggish | Thrashing | Use a smaller/quantized model; swap is a safety net, not capacity |
