---
name: fix-bt-wifi
description: Recover a Jetson whose Bluetooth and Wi-Fi interfere when sharing the 2.4GHz band: reload btusb, unblock rfkill, bring hci0 up, and confirm both radios.
---

# Fix Bluetooth / Wi-Fi 2.4GHz Coexistence Drops

On Jetson, btusb and the Wi-Fi driver often share one antenna path; a soft rfkill block or a stale btusb state shows up as constant disconnects.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Reload the Bluetooth stack and clear rfkill blocks

```bash
sudo modprobe -r btusb && sudo modprobe btusb
sudo rfkill unblock all
sudo hciconfig hci0 up 2>/dev/null || true
hciconfig
```

Expected: `hci0` present and `UP RUNNING`.

## Verify

```bash
rfkill list | grep -q 'Soft blocked: yes' && echo '[FAIL] still soft-blocked' || echo '[OK] no soft block'
hciconfig | grep -q 'UP RUNNING' && echo '[OK] hci0 up'
iw dev 2>/dev/null | grep -E 'Interface|ssid' || echo '[warn] no wifi interface'
```

Expected: No `Soft blocked: yes` in `rfkill list`, `hci0` in `UP RUNNING`, and a Wi-Fi interface still present.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `hciconfig` shows no `hci0` | Bluetooth firmware/service not loaded | `sudo systemctl restart bluetooth`, `dmesg | grep -i blue` |
| Wi-Fi drops only when Bluetooth is active | Antenna coexistence on 2.4GHz | Pin the AP to a 5GHz channel, or disable Bluetooth when not needed |
| `modprobe -r btusb` says module in use | A process holds the device | `sudo systemctl stop bluetooth` first, then reload |
