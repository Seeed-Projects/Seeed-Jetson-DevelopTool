---
name: usb-wifi
description: Detect a Realtek USB-WiFi adapter on a Jetson and install a working driver (dkms package or upstream build), then confirm a usable wireless interface appears.
---

# USB-WiFi Adapter Setup (RTL8811 / 8812 / 8821CU)

Jetson dev kits ship without a reliable Wi-Fi driver for Realtek USB dongles. This skill covers detection, driver install and interface verification.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Detect the adapter and install build dependencies

```bash
sudo apt-get update -qq
sudo apt-get install -y dkms git
lsusb | grep -i '0bda' || echo '[i] no Realtek adapter detected, check the dongle'
```

Expected: a `0bda:xxxx` line from `lsusb`. If there is none, stop — the dongle is not a Realtek one or is not seated.

## Phase 2 — Install the driver

```bash
sudo apt-get install -y rtl8821cu-dkms 2>/dev/null || (git clone --depth=1 https://github.com/morrownr/8821cu-20210916.git /tmp/8821cu && cd /tmp/8821cu && sudo bash install-driver.sh)
```

Expected: `dkms status` reports the module as installed, or the upstream script ends with `Module installed successfully`.

## Verify

```bash
lsmod | grep -qE '8821cu|8822bu|8812au|88x2bu' && echo '[OK] module loaded'
ip -br link | grep -iE 'wlx|wlan' || echo '[FAIL] no wireless interface'
nmcli -t -f DEVICE,TYPE,STATE device status | grep wifi || true
```

Expected: Module listed by `lsmod` **and** at least one `wl*` interface present.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `lsusb` shows no `0bda` device | Dongle not seated / not a Realtek chip | Re-seat or use a supported adapter |
| dkms build fails on `kernel headers` | Missing linux-headers for the running kernel | `sudo apt install linux-headers-$(uname -r)` then rebuild |
| Module loads but no interface | rfkill soft-blocked | `sudo rfkill unblock all` |
| Interface appears then drops | USB power or 2.4GHz interference | Use an externally powered hub; prefer 5GHz |
