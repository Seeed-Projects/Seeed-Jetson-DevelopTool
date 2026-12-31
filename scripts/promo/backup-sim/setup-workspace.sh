#!/usr/bin/env bash
# =============================================================================
# setup-workspace.sh — SIMULATION build for promo video
#
# Fake one-click prepare flow. Does NOT download real NVIDIA packages, does NOT
# run sudo, does NOT touch real hardware. It only:
#   - streams the same [PHASE]/[PROGRESS]/[DOWNLOADS]/[DOWNLOAD_*]/log marker
#     protocol the UI parses, so the page walks through the full wizard;
#   - creates a minimal but REAL directory skeleton that satisfies the UI
#     gates: <root>/bsp/R<version>/Linux_for_Tegra/ with
#       tools/backup_restore/l4t_backup_restore.sh  (exec stub)
#       rootfs/                                     (dir with os-release)
#       recomputer-*.conf                           (board discovery)
#
# Log language follows the app UI language (config.json language key):
# zh-CN → Chinese logs, en → English logs.
#
# Usage:  setup-workspace.sh R<version> --root <dir> [--minimal]
# Env:    SIM_SPEED=<seconds>  sleep per pause point (default 0.8, promo pacing)
#         SIM_LANG=en|zh       force language instead of auto-detect
#
# Never shipped. Switch over with enable.sh / disable.sh (repo-root modules/).
# =============================================================================
set -uo pipefail

SIM_SPEED="${SIM_SPEED:-0.8}"

usage() {
    echo "usage: $0 R<version> --root <dir> [--minimal]" >&2
    exit 2
}

VERSION=""
WORKSPACE=""
MINIMAL=0
while [ "$#" -gt 0 ]; do
    case "$1" in
        R*) VERSION="${1#R}"; shift ;;
        --root) WORKSPACE="${2:-}"; shift 2 ;;
        --minimal) MINIMAL=1; shift ;;
        -h|--help) usage ;;
        *) shift ;;
    esac
done
[ -n "${VERSION}" ] || usage
[ -n "${WORKSPACE}" ] || WORKSPACE="${HOME}/jetson_bsp"

# ── language: follow app UI (config.json), override with SIM_LANG ───────────
if [ -n "${SIM_LANG:-}" ]; then
    LANG_CFG="${SIM_LANG}"
else
    LANG_CFG="$(python3 - <<'PY'
import json, os
p = os.path.expanduser("~/.config/seeed-jetson-tool/config.json")
try:
    d = json.load(open(p))
except Exception:
    print("zh-CN"); raise SystemExit
v = str(d.get("language") or "")
print("en" if v.lower().startswith("en") else "zh-CN")
PY
)"
    LANG_CFG="${LANG_CFG:-zh-CN}"
fi
EN=0
[ "${LANG_CFG}" = "en" ] && EN=1

say() { # say <zh> <en> — single arg returns same text for both languages
    local zh="$1" en="${2:-$1}"
    if [ "${EN}" -eq 1 ]; then printf '%s\n' "${en}"; else printf '%s\n' "${zh}"; fi
}

section() { echo; echo "========== $(say "$1" "$2") =========="; }
progress() { echo "[PROGRESS] $1 $2 $3"; }
ok()   { echo "$(say '[OK]  ' '[OK]   ') $1"; }
warn() { echo "$(say '[WARN]' '[WARN] ') $1"; }
step() { sleep "${SIM_SPEED}"; }
stepn() { local n="$1"; while [ "$n" -gt 0 ]; do step; n=$((n-1)); done; }

rel="${VERSION}"                       # 36.4.3
BSP_TREE="${WORKSPACE}/bsp/R${VERSION}/Linux_for_Tegra"

# ── 1. download phase ───────────────────────────────────────────────────────
section "下载 NVIDIA 官方包: R${VERSION}" "Downloading NVIDIA packages: R${VERSION}"
echo "[PHASE] download"
progress 1 6 "$(say '下载 NVIDIA 底包' 'Fetching Jetson Linux BSP')"

dl() {
    local name="$1" size="$2"
    [ -n "$name" ] || return
    echo "[DOWNLOAD_START] ${name}"
    say "  下载 ${name} (${size}) ..." "  Downloading ${name} (${size}) ..."
    local i pct
    for i in 1 2 3 4 5 6 7 8 9 10; do
        step
        pct=$(( i * 10 ))
        echo "[DOWNLOAD_PROGRESS] ${name} ${pct}%"
        local bar
        bar="$(printf '█%.0s' $(seq 1 $((pct / 5))))"
        say "  ${pct}%|${bar}$(printf ' %.0s' $(seq 1 $((20 - pct / 5))))| ${name}" \
            "  ${pct}%|${bar}$(printf ' %.0s' $(seq 1 $((20 - pct / 5))))| ${name}"
    done
    echo "[DOWNLOAD_DONE] ${name}"
    say "  ${name} 完成" "  ${name} done"
    ok "$(say "${name} 下载完成" "${name} downloaded")"
}

dl "Jetson_Linux_R${rel}_aarch64.tbz2" "6.1 GB"
dl "Tegra_Linux_Sample-Root-Filesystem_R${rel}_aarch64.tbz2" "2.4 GB"
if (( ! MINIMAL )); then
    dl "public_sources.tbz2" "3.8 GB"
fi
progress 2 6 "$(say 'NVIDIA 底包已存在' 'NVIDIA base package ready')"
ok "$(say '下载校验: sha256 一致' 'Checksums verified: sha256 match')"
ok "$(say '库存于: Downloads/ 目录' 'Stored under: Downloads/')"

# ── 2. assemble phase ───────────────────────────────────────────────────────
section "解压装配工作树 bsp/R${VERSION}/Linux_for_Tegra" \
        "Assembling worktree bsp/R${VERSION}/Linux_for_Tegra"
echo "[PHASE] assemble"
stepn 2
echo "$(say '解压 Jetson_Linux_R'${rel}'_aarch64.tbz2 ...' 'Extracting Jetson_Linux_R'${rel}'_aarch64.tbz2 ...')"
stepn 2
echo "$(say '解压 rootfs 归档 ...' 'Extracting rootfs archive ...')"
stepn 2
echo "$(say '合并 Sample-Root-Filesystem 到 rootfs/ ...' 'Merging Sample-Root-Filesystem into rootfs/ ...')"
step
echo "$(say '运行 apply_binaries.sh ...' 'Running apply_binaries.sh ...')"
stepn 2
ok "$(say "解压完成: ${BSP_TREE}" "Extracted: ${BSP_TREE}")"

# ── 3. rootfs phase ─────────────────────────────────────────────────────────
echo "[PHASE] rootfs"
stepn 2
echo "$(say '补全 dtb / 固件 / 驱动 ...' 'Populating dtb / firmware / drivers ...')"
stepn 2
echo "$(say '写入板型 conf (recomputer-*.conf) ...' 'Writing board configs (recomputer-*.conf) ...')"
step
progress 4 6 "$(say 'rootfs 解压完成' 'rootfs extracted')"
ok "$(say 'rootfs 就绪: rootfs/etc/os-release' 'rootfs ready: rootfs/etc/os-release')"

# ── create the real skeleton the UI gates on ────────────────────────────────
mkdir -p "${BSP_TREE}/tools/backup_restore"
mkdir -p "${BSP_TREE}/rootfs/etc"
mkdir -p "${BSP_TREE}/rootfs/bin"

# is_valid_l4t_dir(): <tree>/tools/backup_restore/l4t_backup_restore.sh exists
cat > "${BSP_TREE}/tools/backup_restore/l4t_backup_restore.sh" <<'STUB'
#!/usr/bin/env bash
# SIMULATION stub — promo video only. Real tool lives in the shipped package.
echo "[SIM] l4t_backup_restore.sh stub" >&2
exit 0
STUB
chmod +x "${BSP_TREE}/tools/backup_restore/l4t_backup_restore.sh"

# _is_env_ready(): <tree>/rootfs must be a directory
cat > "${BSP_TREE}/rootfs/etc/os-release" <<'OSR'
NAME="Seeed Jetson (SIMULATION)"
VERSION="R36.4.3"
PRETTY_NAME="Seeed Jetson Sim"
OSR

# discover_boards(): <tree>/recomputer-*.conf
for board in recomputer-orin-j401 recomputer-orin-super-j401; do
    cat > "${BSP_TREE}/${board}.conf" <<CONF
# SIMULATION board conf — promo video only
CONF
done

ok "$(say "工作树就绪: ${BSP_TREE}" "Worktree ready: ${BSP_TREE}")"
echo "[PHASE] done"
progress 6 6 "$(say '工作区准备完成' 'Workspace ready')"
echo
section "完成" "Done"
say "  工作区:   ${WORKSPACE}" "  Workspace: ${WORKSPACE}"
say "  版本:     R${VERSION}" "  Version:   R${VERSION}"
say "  BSP 树:   ${BSP_TREE}" "  BSP tree:  ${BSP_TREE}"
exit 0