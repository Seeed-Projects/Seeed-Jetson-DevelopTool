#!/usr/bin/env bash
# deploy_yolo.sh — one-click YOLO environment deployment for NVIDIA Jetson.
# 一键部署 YOLO 环境到 Jetson（YOLOv8 / YOLOv11 / YOLOv26 + TensorRT）。
#
# Usage:
#   bash deploy_yolo.sh [options]
#
# Options:
#   --env NAME              conda env name (default: ultralytics; Python 3.10, wheels are cp310)
#   --model-family FAMILY   yolov8 | yolo11 | yolo26 (default: yolo11)
#   --models LIST           comma-separated model names to download/export
#                           (default: <family>n, e.g. yolo11n)
#   --skip-export           skip TensorRT .engine export (environment only)
#   --skip-camera           skip camera udev rules
#   --mirror URL            pip mirror; default is Tsinghua PyPI mirror
#   --conda-mirror URL      conda channel mirror for `conda create`;
#                           default is Tsinghua conda mirror ("" disables)
#   --force                 bypass the JetPack version gate (troubleshooting only)
#   -h|--help               show this help
#
# Idempotent: re-running is safe; completed steps are skipped.
# Requires: conda installed on the Jetson (Miniconda/Anaconda/Miniforge).

set -euo pipefail

# ── Defaults ──────────────────────────────────────────────────────────────────
ENV_NAME="ultralytics"
MODEL_FAMILY=""     # filled from skill dir name below
MODELS=""
DO_EXPORT=1
DO_CAMERA=1
PIP_MIRROR=""
CONDA_MIRROR=""
FORCE=0
MODEL_DIR="$HOME/ultralytics_data"

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALLER="$SKILL_DIR/scripts/install_ultralytics.sh"

# Infer the default model family from the skill directory name, so the same
# scripts power three skill cards:
#   deploy-yolov8-env -> yolov8 (yolov8n)   deploy-yolo26-env -> yolo26 (yolo26n)
#   anything else      -> yolo11 (yolo11n, classic default)
_skill_base="$(basename "$SKILL_DIR")"
case "$_skill_base" in
  *v8*)      DEFAULT_MODEL_FAMILY="yolov8" ;;
  *26*)      DEFAULT_MODEL_FAMILY="yolo26" ;;
  *)         DEFAULT_MODEL_FAMILY="yolo11" ;;
esac
MODEL_FAMILY="$DEFAULT_MODEL_FAMILY"

deploy_log()  { echo "[deploy] $*"; }
deploy_warn() { echo "[WARN]   $*" >&2; }
deploy_die()  { echo "[STOP]   $*" >&2; exit 1; }

# ── Args ──────────────────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
  case "$1" in
    --env)           ENV_NAME="$2"; shift 2 ;;
    --model-family)  MODEL_FAMILY="$2"; shift 2 ;;
    --models)        MODELS="$2"; shift 2 ;;
    --skip-export)   DO_EXPORT=0; shift ;;
    --skip-camera)   DO_CAMERA=0; shift ;;
    --mirror)        PIP_MIRROR="$2"; shift 2 ;;
    --conda-mirror)  CONDA_MIRROR="$2"; shift 2 ;;
    --force)         FORCE=1; shift ;;
    -h|--help)       sed -n '1,40p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) deploy_die "Unknown arg: $1 (see --help)" ;;
  esac
done

case "$MODEL_FAMILY" in
  yolov8|yolo11|yolo26) ;;
  *) deploy_die "Unknown --model-family '$MODEL_FAMILY'. Valid: yolov8 | yolo11 | yolo26" ;;
esac

[[ -f "$INSTALLER" ]] || deploy_die "Installer not found: $INSTALLER (keep install_ultralytics.sh next to deploy_yolo.sh)"

# ── Step 0: host checks ───────────────────────────────────────────────────────
ARCH="$(uname -m 2>/dev/null || true)"
OS="$(uname -s 2>/dev/null || true)"
[[ "$OS" == "Linux" && "$ARCH" == "aarch64" ]] \
  || deploy_die "This skill must run on an NVIDIA Jetson (aarch64 Linux), got: $OS/$ARCH"

L4T_VER=""
if [[ -f /etc/nv_tegra_release ]]; then
  L4T_VER="$(head -1 /etc/nv_tegra_release)"
elif command -v dpkg-query >/dev/null 2>&1; then
  L4T_VER="$(dpkg-query -W -f='${Version}' nvidia-l4t-core 2>/dev/null || true)"
fi
L4T_MAJOR="$(printf '%s' "$L4T_VER" | grep -oE '[0-9]+' | head -1 || true)"
deploy_log "Device: $OS/$ARCH  L4T: ${L4T_VER:-unknown}"
if [[ -n "$L4T_MAJOR" ]] && (( L4T_MAJOR < 36 )); then
  if [[ "$FORCE" -eq 1 ]]; then
    deploy_warn "JetPack 5.x (L4T $L4T_MAJOR) — CUDA 11 blocks torch 2.8; continuing anyway (--force)..."
  else
    deploy_die "JetPack 5.x (L4T $L4T_MAJOR) is not supported (torch 2.8 needs CUDA 12+). Upgrade to JetPack 6.0+ or pass --force."
  fi
fi

# Conda auto-detect (same probe list as install_ultralytics.sh)
CONDA_BIN=""
for _p in \
  "$(command -v conda 2>/dev/null)" \
  "$HOME/miniconda3/bin/conda" \
  "$HOME/anaconda3/bin/conda" \
  "$HOME/miniforge3/bin/conda" \
  "$HOME/mambaforge/bin/conda" \
  "/opt/conda/bin/conda" \
  "/usr/local/conda/bin/conda"; do
  if [[ -n "$_p" && -x "$_p" ]]; then
    CONDA_BIN="$_p"
    break
  fi
done
[[ -z "$CONDA_BIN" ]] && deploy_die "conda not found. Install Miniconda first:
  wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-aarch64.sh
  bash Miniconda3-latest-Linux-aarch64.sh"
deploy_log "conda found: $CONDA_BIN"

# ── Step 1: core environment (conda + torch/torchvision + ultralytics) ────────
deploy_log "Phase 1/3 — core environment (GPU torch / torchvision / ultralytics), family=$MODEL_FAMILY"
INSTALLER_OPTS=(--env "$ENV_NAME" --model-family "$MODEL_FAMILY" --phase all)
if [[ -n "$CONDA_MIRROR" ]]; then
  INSTALLER_OPTS+=(--conda-mirror "$CONDA_MIRROR")
fi
PIP_MIRROR="$PIP_MIRROR" bash "$INSTALLER" "${INSTALLER_OPTS[@]}"

# ── Step 2: camera permissions ─────────────────────────────────────────────────
if [[ "$DO_CAMERA" -eq 1 ]]; then
  deploy_log "Phase 2/3 — camera udev permissions"
  if id -nG | grep -qw video; then
    deploy_log "user already in 'video' group — skip"
  else
    sudo usermod -aG video "$USER"
    deploy_log "added '$USER' to 'video' group (re-login required for the new group)"
  fi
  if [[ -f /etc/udev/rules.d/99-usb-cameras.rules ]]; then
    deploy_log "camera udev rules already present — skip"
  else
    sudo tee /etc/udev/rules.d/99-usb-cameras.rules > /dev/null <<'EOF'
KERNEL=="video[0-9]*", MODE="0666"
SUBSYSTEM=="usb", ATTRS{idVendor}=="046d", MODE="0666"
SUBSYSTEM=="usb", ATTRS{idVendor}=="05a3", MODE="0666"
EOF
    sudo udevadm control --reload-rules && sudo udevadm trigger
    deploy_log "camera udev rules installed"
  fi
else
  deploy_log "Phase 2/3 — camera permission skipped (--skip-camera)"
fi

# ── Step 3: models + optional TensorRT export ─────────────────────────────────
if [[ -z "$MODELS" ]]; then
  MODELS="${MODEL_FAMILY}n"   # e.g. yolo11n
fi
IFS=',' read -ra MODEL_LIST <<< "$MODELS"
mkdir -p "$MODEL_DIR"
deploy_log "Phase 3/3 — models in $MODEL_DIR: ${MODEL_LIST[*]}"

for model in "${MODEL_LIST[@]}"; do
  [[ -n "$model" ]] || continue
  pt="$MODEL_DIR/$model.pt"
  engine="$MODEL_DIR/$model.engine"

  if [[ ! -f "$pt" ]]; then
    if [[ "$MODEL_FAMILY" == "yolo26" ]]; then
      deploy_warn "$model.pt missing — yolo26 weights come from the yolov26_jetson repo (cloned in Phase 1). Re-run the installer or check $HOME/yolov26_jetson/."
      continue
    fi
    deploy_log "downloading $model.pt (auto-download via ultralytics)..."
    (cd "$MODEL_DIR" && "$CONDA_BIN" run -n "$ENV_NAME" python3 -c \
      "from ultralytics import YOLO; YOLO('$model.pt')")
  else
    deploy_log "$model.pt already present — skip download"
  fi

  if [[ "$DO_EXPORT" -eq 1 ]]; then
    if [[ -f "$engine" ]]; then
      deploy_log "$model.engine already present — skip export"
    else
      deploy_log "exporting $model → TensorRT engine (device 0, half) — this can take several minutes..."
      (cd "$MODEL_DIR" && "$CONDA_BIN" run -n "$ENV_NAME" yolo export model="$model.pt" format=engine device=0 half=True)
    fi
  fi
done

# ── Verify + summary ───────────────────────────────────────────────────────────
deploy_log "Verifying environment..."
"$CONDA_BIN" run -n "$ENV_NAME" python3 - <<'PY'
import torch, torchvision, ultralytics
print(f"  torch       {torch.__version__}  (cuda_available={torch.cuda.is_available()})")
print(f"  torchvision {torchvision.__version__}")
print(f"  ultralytics {ultralytics.__version__}")
PY

deploy_log "[OK] YOLO environment ready"
deploy_log "  Activate:   conda activate $ENV_NAME"
deploy_log "  Models dir: $MODEL_DIR  (family: $MODEL_FAMILY)"
deploy_log "  Quick test: conda run -n $ENV_NAME python3 -c \"from ultralytics import YOLO; YOLO('$MODEL_DIR/${MODEL_LIST[0]}.pt')\""