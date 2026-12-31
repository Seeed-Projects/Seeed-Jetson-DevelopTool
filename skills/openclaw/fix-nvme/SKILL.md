---
name: fix-nvme
description: Enumerate the NVMe device, inspect its partition table and filesystem, and determine whether the Jetson is actually booting from the SSD or still from eMMC/SD.
---

# Diagnose NVMe SSD Boot / Mount Problems

Most 'SSD boot failed' reports are a boot-order problem, not a dead drive: the rootfs is on NVMe but extlinux still points at eMMC.

## Execution model

Run one phase at a time. After each phase, verify the expected result before continuing.
- If a phase succeeds → print `[OK]` and move to the next phase.
- If a phase fails → print `[STOP]`, consult the failure decision tree, and ask the user before retrying.
- A skill is only successful when the **Verify** section passes. Exit code 0 alone is not success.

## Phase 1 — Enumerate storage and install nvme-cli

```bash
lsblk -d -o NAME,TYPE,SIZE,MODEL
sudo apt-get install -y nvme-cli
sudo nvme list
sudo parted -l 2>/dev/null | grep -A3 nvme
```

Expected: an `nvme0n1` device with a partition table.

## Phase 2 — Check where the root filesystem actually lives

```bash
findmnt -n -o SOURCE /
cat /boot/extlinux/extlinux.conf | grep -E 'root=|APPEND' | head -5
```

Expected: `/` resolves to `/dev/nvme0n1p1` when booting from SSD.

## Verify

```bash
sudo nvme list | grep -q nvme0n1 && echo '[OK] nvme visible'
findmnt -n -o SOURCE / | grep -q nvme && echo '[OK] rootfs on NVMe' || echo '[FAIL] still booting from eMMC/SD'
sudo dmesg | grep -i nvme | tail -5
```

Expected: NVMe device visible to `nvme list` **and** `/` mounted from an `nvme*` device.

## Failure decision tree

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| No `nvme0n1` in `lsblk` | Drive not detected at PCIe level | `lspci | grep -i nvme`; reseat the M.2 card; check the key (B/M) |
| NVMe visible but rootfs is on mmcblk | Boot order / extlinux still on eMMC | Re-flash to NVMe with the SDK Manager 'NVMe' target, or fix extlinux root= |
| `nvme list` shows the drive but mounts fail | Filesystem corruption | `sudo fsck -f /dev/nvme0n1p1` from a live/recovery boot |
