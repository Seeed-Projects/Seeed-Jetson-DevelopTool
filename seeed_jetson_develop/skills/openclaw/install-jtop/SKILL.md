---
name: install-jtop
description: Install jetson-stats and start the jtop service so GPU/CPU/memory/power can be watched in real time from a terminal or over SSH.
---

# Install jtop (jetson-stats) Monitoring

jtop is the first thing an AE asks for on a customer device — it shows clocks, throttling and power mode in one screen.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Install jetson-stats

```bash
sudo pip3 install -U jetson-stats
sudo systemctl restart jtop.service
jtop --version
```

Expected: a version string such as `4.x.x`.

## Verify

```bash
jtop --version
systemctl is-active jtop.service
timeout 8 jtop --once 2>/dev/null | head -20 || echo '[warn] jtop --once unsupported on this version'
```

Expected: `jtop --version` prints a version and `systemctl is-active jtop.service` returns `active`.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `pip3 install` warns about running as root | pip running outside a venv | Harmless; alternatively `sudo apt install python3-pip` then `pip3 install --user` |
| Service fails to start | Stale socket from a previous version | `sudo systemctl status jtop`, `sudo rm -f /run/jtop.sock`, restart |
| `jtop: command not found` after install | Script not on PATH | `sudo /usr/local/bin/jtop` or re-login |
