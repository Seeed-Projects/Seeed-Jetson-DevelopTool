---
name: proxy-config
description: Point pip at a fast mirror (Tsinghua TUNA by default) and document the apt/docker proxy settings needed on networks where pypi.org is slow or blocked.
---

# Configure pip / apt Mirrors and Proxy

On CN networks a bare `pip install` is the single most common reason an install phase 'hangs'.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Point pip at a mirror and verify

```bash
pip3 config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
pip3 config list
pip3 download --no-deps -q -d /tmp/piptest requests && echo '[OK] mirror reachable'
```

Expected: the config lists `global.index-url`, and the download succeeds.

## Phase 2 — apt and docker are configured separately

```bash
grep -rh Proxy /etc/apt/apt.conf.d/ 2>/dev/null || echo '[i] no apt proxy set'
cat /etc/docker/daemon.json 2>/dev/null || echo '[i] no docker proxy set'
```

Expected: you now know whether apt/docker still need a proxy; pip alone does not fix them.

## Verify

```bash
pip3 config list | grep -q index-url && echo '[OK] pip mirror set'
timeout 30 pip3 download --no-deps -q -d /tmp/piptest requests && echo '[OK] install path works'
```

Expected: `pip3 config list` shows the mirror **and** a real download from it succeeds.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| Mirror set but install still slow | Other tool (apt/docker) is the slow one | Configure `/etc/apt/apt.conf.d/95proxy` or `daemon.json` separately |
| TLS error against the mirror | Corporate TLS interception | Use the internal mirror, or import the corporate CA |
| `pip3: command not found` | pip missing | `sudo apt install python3-pip` |
