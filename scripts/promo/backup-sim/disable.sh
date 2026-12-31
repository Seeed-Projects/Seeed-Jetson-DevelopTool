#!/usr/bin/env bash
# =============================================================================
# disable.sh — remove the SIMULATION override, restore the real scripts
#
# Deletes only <repo-root>/modules/backup_restore/scripts/ (which exists solely
# as the promo override) and prunes now-empty parents. The packaged scripts in
# seeed_jetson_develop/modules/... are untouched and become authoritative again.
# =============================================================================
set -euo pipefail

SIM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SIM_DIR}/../../.." && pwd)"
DST="${REPO_ROOT}/modules/backup_restore/scripts"

if [ ! -d "${DST}" ]; then
    echo "模拟脚本未启用 (${DST} 不存在), 无需恢复。"
    exit 0
fi

rm -f "${DST}/setup-workspace.sh" "${DST}/jetson-backup-restore.sh"
rm -rf "${DST}/bin"
rmdir "${DST}" 2>/dev/null || true
rmdir "$(dirname "${DST}")" 2>/dev/null || true
rmdir "$(dirname "$(dirname "${DST}")")" 2>/dev/null || true

echo "模拟脚本已移除 → 真实脚本恢复生效 (seeed_jetson_develop/modules/backup_restore/scripts/)。"