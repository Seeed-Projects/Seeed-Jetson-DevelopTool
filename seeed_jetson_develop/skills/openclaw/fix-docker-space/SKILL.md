---
name: fix-docker-space
description: Free disk on a Jetson whose rootfs is full because of dangling images, stopped containers and orphaned volumes; measures before and after.
---

# Reclaim Docker Disk Space

Jetson rootfs is small (often 32-64GB) and a few CUDA base images will fill it. This is the safe, non-destructive cleanup.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Measure current usage

```bash
df -h /
docker system df
```

Record the free space — you will compare against it in Verify.

## Phase 2 — Prune unused objects

```bash
docker container prune -f
docker image prune -f
docker volume prune -f
```

Expected: each command reports reclaimed space. `prune -a` is deliberately NOT used — it would delete images you still need.

## Verify

```bash
docker system df
df -h /
```

Expected: `df -h /` free space increased versus Phase 1, and `docker system df` no longer lists dangling images.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `permission denied` on docker commands | User not in the docker group | `sudo usermod -aG docker $USER` then re-login |
| Prune reclaims almost nothing but disk is full | Container logs, not images | `sudo truncate -s 0 /var/lib/docker/containers/*/*-json.log` |
| Disk still full after prune | Something outside docker | `sudo du -xh --max-depth=1 / | sort -h | tail` |
