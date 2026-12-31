---
name: max-performance
description: Switch the Jetson to its maximum power mode and pin clocks to maximum, then confirm the mode actually changed — for benchmarking and inference.
---

# Enable Max Performance Mode (nvpmodel + jetson_clocks)

Default power modes leave clocks DVFS-governed, which makes benchmark numbers noisy and low.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Read the current mode, set MAXN, pin clocks

```bash
sudo nvpmodel -q
sudo nvpmodel -m 0
sudo jetson_clocks
sudo nvpmodel -q
```

Expected: the mode index changes to `0` (MAXN) and `jetson_clocks` prints no error.

## Verify

```bash
sudo nvpmodel -q | grep -q 'NV Power Mode: MAXN' && echo '[OK] MAXN' || echo '[FAIL] not MAXN'
sudo jetson_clocks --show 2>/dev/null | grep -E 'cpu.*cur|gpu.*cur|emc.*cur' || true
```

Expected: `nvpmodel -q` reports `MAXN` and the clocks show their maximum values.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| Mode does not change | Some L4T versions need a reboot | Reboot, then re-check with `nvpmodel -q` |
| `jetson_clocks` errors on EMC | Not permitted on this SKU | Ignore the EMC line; CPU/GPU pinning still applies |
| Device throttles under load | Thermal / power budget | Check `jtop` temperatures; ensure the fan runs (see `fan-fullspeed`) |
