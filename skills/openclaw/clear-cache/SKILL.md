---
name: clear-cache
description: Safely free disk on a Jetson by removing unneeded apt packages, purging caches and vacuuming the systemd journal, with before/after free space.
---

# Reclaim Disk Space (apt / pip / journal)

Rootfs fills up on small modules; this is the low-risk cleanup that does not touch user data or docker.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Measure, clean, measure

```bash
df -h /
sudo apt-get autoremove -y && sudo apt-get autoclean
pip3 cache purge 2>/dev/null || true
sudo journalctl --vacuum-size=100M
df -h /
```

Expected: free space at the end is larger than at the start.

## Verify

```bash
df -h / | tail -1
journalctl --disk-usage
test $(df --output=avail -BG / | tail -1 | tr -dc 0-9) -gt 2 && echo '[OK] >2G free' || echo '[FAIL] still tight'
```

Expected: Free space increased and the journal is at or below 100M.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `Could not get lock /var/lib/dpkg/lock` | Another apt process running | Wait, or `sudo systemctl stop unattended-upgrades` |
| pip cache purge frees nothing | pip not installed / cache elsewhere | `rm -rf ~/.cache/pip` |
| Still low on space | Something else is large | `sudo du -xh --max-depth=1 / | sort -h | tail -10` |
