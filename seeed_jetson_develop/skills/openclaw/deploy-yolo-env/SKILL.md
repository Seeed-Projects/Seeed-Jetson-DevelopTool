---
name: deploy-yolo-env
description: 一键在 NVIDIA Jetson（JetPack 6.0+/7.x）上部署 YOLO 推理环境：GPU torch/torchvision + ultralytics + TensorRT 引擎导出 + 相机权限，幂等可重跑。
description_en: "One-click YOLO inference environment on NVIDIA Jetson (JetPack 6.0+/7.x): GPU torch/torchvision + ultralytics + TensorRT engine export + camera permissions. Idempotent, safe to rerun."
triggers:
  - 一键部署 YOLO
  - 部署 YOLO 环境
  - 配置 YOLO 推理环境
  - YOLO 环境安装
  - deploy yolo on jetson
  - yolo environment setup
  - YOLO + TensorRT
examples:
  - 帮我在 reComputer 上一键部署 YOLO 环境
  - Deploy YOLO environment to my Jetson
  - 给 Orin Nano 配置 YOLOv8 + TensorRT 推理环境
---

# 一键部署 YOLO 环境到 Jetson（deploy-yolo-env）

在 NVIDIA Jetson（JetPack 6.0+ 或 7.x，aarch64）上一键完成 YOLO 推理环境的**完整部署**：
GPU 版 PyTorch + torchvision、onnxruntime-gpu、ultralytics、系统 TensorRT 链接、
相机 udev 权限、模型权重下载与可选 TensorRT `.engine` 导出，最后自动校验环境。

支持模型族：`yolov8` / `yolo11` / `yolo26`（默认 `yolo11`）。

## 适用条件

| 条件 | 要求 |
| --- | --- |
| 设备 | NVIDIA Jetson（Seeed reComputer / reServer / Orin 系列） |
| 系统 | Ubuntu aarch64，JetPack 6.0+（L4T 36.x）或 JetPack 7.x（L4T 39.x+） |
| conda | 已安装 Miniconda / Anaconda / Miniforge（脚本自动探测常见路径） |
| 网络 | 可访问 PyPI / GitHub / pytorch.org（JP6 下载 Seeed nv wheel 约 900 MB；JP7 走上游 cu132 源） |
| 磁盘 / 内存 | ≥ 20 GB 空闲、≥ 8 GB 内存（TensorRT 导出阶段资源占用高） |

JetPack 5.x（L4T 35.x）的 CUDA 11 不满足 torch 2.8 的 CUDA 12 要求，脚本会直接拦截（`--force` 可跳过，但不建议）。

## JetPack 版本 → torch 策略（脚本自动检测，无需手动指定）

| JetPack | L4T | Python | torch / torchvision 来源 |
| --- | --- | --- | --- |
| 6.0–6.2 | 36.x | 3.10 | NVIDIA `nv` wheel：`torch-2.8.0a0+gitba56102` / `torchvision-0.23.0`（Seeed SharePoint 下载，约 900 MB） |
| 7.0+ | 39.x+ | 3.12 | 上游 cu132：`pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132`（官方推荐，无需本地 wheel） |

## 一键执行

`SKILL` 是本技能所在目录：GUI 安装后为 `~/.agents/skills/deploy-yolo-env` 或 `~/.claude/skills/deploy-yolo-env`，仓库内为 `skills/<agent>/deploy-yolo-env`。

```bash
bash "$SKILL/scripts/deploy_yolo.sh" --env ultralytics --model-family yolo11
```

执行后按顺序完成全部步骤并自动打印校验结果与使用方法（`conda activate <env>` 即可推理）。
全程幂等：已完成的步骤自动跳过，可安全重跑、断点续跑。

## 参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--env NAME` | `ultralytics` | conda 环境名（JP6 为 Python 3.10 / cp310 wheel；JP7 自动用 Python 3.12） |
| `--model-family F` | `yolo11` | `yolov8` / `yolo11` / `yolo26` |
| `--models LIST` | 检测模型 `n` 档（如 `yolo11n`） | 逗号分隔要下载 / 导出的模型，如 `yolo11n,yolo11n-pose,yolo11n-seg` |
| `--skip-export` | 关 | 跳过 TensorRT `.engine` 导出（只装环境） |
| `--skip-camera` | 关 | 跳过相机 udev 权限配置 |
| `--mirror URL` | 清华 PyPI 镜像 | pip 镜像源（传 `https://pypi.org/simple` 用官方源；传 `""` 禁用） |
| `--conda-mirror URL` | 清华 conda 镜像 | `conda create` 使用的 channel 镜像（默认清华，传 `--conda-mirror ""` 用官方源） |
| `--force` | 关 | 跳过 JetPack 版本硬性检查（仅排查用） |

> 注：JP7.x（L4T 39.x+）下 torch/torchvision 从官方 `download.pytorch.org/whl/cu132` 安装——若网络访问该源较慢，可先在能上网的机器下载 cu132 的 `linux_aarch64` wheel 放入 `~/wheels/`，脚本无需改动（cu132 模式直接 `pip install` 全部满足后跳过下载阶段）。

## 流程

| 步骤 | 内容 | 耗时 |
| --- | --- | --- |
| 1 | 系统信息与 JetPack 版本门禁（aarch64 + L4T ≥ 36） | 秒级 |
| 2 | conda 环境（JP6: python=3.10 / JP7: python=3.12）创建 / 修复 + 模型族初始化 + cuSPARSELt | 约 1 min |
| 3 | torch 获取（JP6 下载 nv wheel ~900 MB；JP7 走 cu132 上游源） | 15–25 min |
| 4 | 安装 GPU torch + CUDA 校验（JP7 提示 CC 8.7 警告属正常） | 约 2 min |
| 5 | onnxruntime-gpu / numpy 1.26 / opencv 4.10 / ultralytics + 系统 TensorRT 链接 | 约 8 min |
| 6 | 重装 torch（ultralytics 会覆盖）+ 终校验（CUDA / 版本 / NMS） | 约 3 min |
| 7 | 相机 udev 权限 + 模型下载 + TensorRT 引擎导出 | 3–15 min |

## 失败决策树

脚本与安装器会在关键失败点打印 `[STOP]` / `[FAIL]` 标记：

| 输出 | 处理 |
| --- | --- |
| `[STOP] conda not found` | 先装 Miniconda：`wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-aarch64.sh` 后执行该脚本 |
| `[STOP] wheel download failed` / `[error] Got HTML response` | （仅 JP6）SharePoint 分享链接过期：去 [NVIDIA 论坛](https://forums.developer.nvidia.com/t/pytorch-2-8-wheel-for-jetpack-6-2/341339) 或 [Seeed wiki（Install torch on reComputer）](https://github.com/Seeed-Studio/wiki-documents/blob/docusaurus-version/sites/en/docs/Edge/NVIDIA_Jetson/Application/Developer_Tools/Install_torch_on_reComputer.md) 取 JetPack 6.x 官方 wheel 放到 `~/wheels/` 后重跑 |
| `[STOP] torch.cuda.is_available() = False` | wheel 损坏（JP6）：`rm ~/wheels/*.whl` 后重跑；JP7：确认 `python3 -c "import torch; print(torch.__version__, torch.version.cuda)"` 输出版本与 `13.2` |
| `[WARN] CUDA NMS` / `onnxruntime ... unavailable` | 非致命：TensorRT `.engine` 推理不受影响，可继续使用 |
| `[WARN] compute capability (CC) 8.7` | （JP7）PyTorch 上游包内置 sm_80，可在 Orin (CC 8.7) 直接运行，提示无害，可忽略 |
| `[FAIL] Some checks failed` | 查看输出中 ✗ 项（仅 CUDA / torch / torchvision / numpy / opencv / ultralytics 为必须项），对照 `references/guide.md` 的排查表 |
| `[STOP] JetPack 5.x ... not supported` | 升级到 JetPack 6.0+（或用 `--force` 自担风险） |
| 卡住超过 5 分钟无输出 | 多为网络问题：取消后重试 |

## 完成后

```text
conda activate ultralytics
python3 -c "from ultralytics import YOLO; YOLO('/home/<user>/ultralytics_data/yolo11n.engine')"
sudo nvpmodel -m 0 && sudo jetson_clocks    # 可选：满血性能模式
```

详细手把手步骤、参数示例与常见问题见 `references/guide.md`；
JetPack / 模型族 / 版本约束见 `references/jetpack_compatibility_matrix.json`。