#!/usr/bin/env bash
# =============================================================================
# enable.sh — switch the Backup & Restore page to the SIMULATION scripts
#
# Copies the promo sim scripts into <repo-root>/modules/backup_restore/scripts/.
# resolve_runtime_path() resolves <PROJECT_ROOT>/<rel> FIRST (before the
# packaged seeed_jetson_develop/... copy), so the UI silently picks up the
# simulation. Real shipped scripts are NEVER touched; disable.sh removes the
# override and the app instantly returns to the real tooling.
#
# Usage:  enable.sh
#         SIM_SPEED=<seconds>  pacing for the sim scripts (default 0.4)
# =============================================================================
set -euo pipefail

SIM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SIM_DIR}/../../.." && pwd)"
DST="${REPO_ROOT}/modules/backup_restore/scripts"

[ -f "${SIM_DIR}/setup-workspace.sh" ] || { echo "missing ${SIM_DIR}/setup-workspace.sh" >&2; exit 1; }
[ -f "${SIM_DIR}/jetson-backup-restore.sh" ] || { echo "missing ${SIM_DIR}/jetson-backup-restore.sh" >&2; exit 1; }

mkdir -p "${DST}"
cp "${SIM_DIR}/setup-workspace.sh" "${DST}/setup-workspace.sh"
cp "${SIM_DIR}/jetson-backup-restore.sh" "${DST}/jetson-backup-restore.sh"
chmod +x "${DST}/setup-workspace.sh" "${DST}/jetson-backup-restore.sh"

# Fake lsusb (NVIDIA APX device) so the "wait for Recovery" pre-check passes
# without real hardware. Real lsusb path is injected at install time.
REAL_LSUSB="$(command -v lsusb || echo /usr/bin/lsusb)"
mkdir -p "${DST}/bin"
cp "${SIM_DIR}/lsusb" "${DST}/bin/lsusb"
sed -i "s|@REAL_LSUSB@|${REAL_LSUSB}|" "${DST}/bin/lsusb"
chmod +x "${DST}/bin/lsusb"

echo "SIM scripts enabled → ${DST}"
echo "SIM fake lsusb    → ${DST}/bin/lsusb (real: ${REAL_LSUSB})"
echo
echo "启动应用(需带 PATH 前缀才能命中 fake lsusb):"
echo "  PATH=\"${DST}/bin:\$PATH\" python3 run_v2.py [--debug-console]"
echo
echo "  - Backup & Restore 页会自动使用模拟脚本 (准备/备份/恢复全流程可跑)。"
echo "  - 无需真实 Jetson 设备 / Recovery 模式 / sudo 密码。"
echo "  - 『等待设备进入 Recovery』也能直接通过 (fake 0955:7323)。"
echo "  - 左下角设备状态: 启动时加 SIM_DEVICE_LABEL=recovery(绿)/ssh(蓝) 伪造已连接。"
echo "  - 录完宣传片运行 disable.sh 立即恢复真实脚本。"
echo "  - 可选 SIM_SPEED=0.1 加速 / 1.5 放慢节奏。"