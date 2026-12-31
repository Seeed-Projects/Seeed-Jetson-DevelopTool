---
name: ssh-keygen
description: Generate an RSA/ed25519 key on the Jetson (or a PC) and install the public key on a target host so that SSH and scp stop asking for a password.
---

# Set Up Passwordless SSH

Every remote-development workflow (rsync, VS Code Remote, OTA scripts) breaks when it stops for a password prompt.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Generate a key if there is none

```bash
[ -f ~/.ssh/id_rsa ] || ssh-keygen -t rsa -b 4096 -N '' -f ~/.ssh/id_rsa
cat ~/.ssh/id_rsa.pub
```

Expected: a public key on one line.

## Phase 2 — Install it on the target host

```bash
ssh-copy-id <user>@<host>
```

Expected: `Number of key(s) added: 1`. If `ssh-copy-id` is unavailable, append the key to `~/.ssh/authorized_keys` on the target manually.

## Verify

```bash
test -f ~/.ssh/id_rsa && echo '[OK] key exists'
ssh-keygen -lf ~/.ssh/id_rsa.pub
ssh -o BatchMode=yes -o ConnectTimeout=5 <user>@<host> true && echo '[OK] passwordless' || echo '[FAIL] still prompting'
```

Expected: `ssh -o BatchMode=yes` returns 0 — no password prompt.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| Still asks for a password | Remote file permission too open | `chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys` on the target |
| `Permission denied (publickey)` | Key not in authorized_keys / wrong user | Re-run `ssh-copy-id`, verify with `ssh -v` |
| `UNPROTECTED PRIVATE KEY FILE` | Local key mode not 600 | `chmod 600 ~/.ssh/id_rsa` |
