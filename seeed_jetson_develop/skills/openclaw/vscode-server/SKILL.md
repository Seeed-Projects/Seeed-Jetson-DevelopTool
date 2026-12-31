---
name: vscode-server
description: Install code-server on a Jetson, enable the per-user systemd service, and confirm it serves on port 8080 with a known password.
---

# Deploy code-server (VS Code in the Browser)

Gives a customer a full IDE over the network without touching their Windows/macOS environment.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Install and enable the service

```bash
curl -fsSL https://code-server.dev/install.sh | sh
sudo systemctl enable --now code-server@$USER
echo "open http://$(hostname -I | awk '{print $1}'):8080"
grep -E 'password|auth' ~/.config/code-server/config.yaml
```

Expected: service enabled, config file with a password.

## Verify

```bash
code-server --version | head -1
systemctl is-active code-server@$USER
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080
```

Expected: Version printed, service `active`, and curl returns `302` (redirect to login) or `200`.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| Install script fails behind a proxy | No HTTP(S)_PROXY exported | `export HTTPS_PROXY=...` then re-run the installer |
| `curl` returns `000` | Port not listening | `systemctl status code-server@$USER`, `journalctl -u code-server@$USER -n 30` |
| Port 8080 already in use | Another service | Edit `bind-addr` in `~/.config/code-server/config.yaml` |
