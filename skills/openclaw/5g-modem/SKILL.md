---
name: 5g-modem
description: Install usb-modeswitch and ModemManager for Quectel-class 5G/LTE modules, switch the device out of mass-storage mode, and confirm the modem is visible to ModemManager.
---

# 5G / LTE Modem Setup (Quectel EC20 / EC25 / EM05 / RM500Q)

Cellular modules enumerate as USB storage first; without modeswitch and ModemManager they never become a usable WWAN interface.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Install modem tooling

```bash
sudo apt-get update -qq
sudo apt-get install -y usb-modeswitch usb-modeswitch-data ppp modemmanager
```

Expected: packages installed without error.

## Phase 2 — Confirm the module is present and let ModemManager pick it up

```bash
lsusb | grep -iE 'quectel|sierra|huawei' || echo '[i] no 5G module detected'
sudo systemctl restart ModemManager
mmcli -L
```

Expected: `mmcli -L` lists at least one `/org/freedesktop/ModemManager1/Modem/N`.

## Verify

```bash
mmcli -L | grep -q Modem && echo '[OK] modem registered'
mmcli -m 0 2>/dev/null | grep -E 'state|access tech|operator name' || true
ip link | grep -E 'wwan|usb0' || echo '[warn] no WWAN netdev yet'
```

Expected: `mmcli -L` lists a modem and `mmcli -m 0` reports `state: registered` once a SIM with service is inserted.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `lsusb` shows the vendor ID but `mmcli -L` is empty | Device still in storage mode | `sudo usb_modeswitch -v <vid> -p <pid> -J`, then restart ModemManager |
| `state: locked` / `state: disabled` | SIM PIN or radio off | `mmcli -m 0 --sim 0 --pin=<PIN>`, `mmcli -m 0 --enable` |
| Modem disappears after reboot | No udev rule / power | Use a powered USB port or add a udev rule for the vendor ID |
