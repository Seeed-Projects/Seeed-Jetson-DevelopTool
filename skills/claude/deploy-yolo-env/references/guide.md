# deploy-yolo-env 部署指南

本指南是 `deploy-yolo-env` 技能的手把手参考：安装流程、参数示例、验证与常见问题。

## 1. 一键命令

```bash
bash ~/.agents/skills/deploy-yolo-env/scripts/deploy_yolo.sh --env ultralytics --model-family yolo11
```

- 默认模型族 `yolo11`；可选 `yolov8` / `yolo11` / `yolo26`。
- 默认下载并导出检测模型 `yolo11n`（n 档）。
- 全部步骤幂等：已完成的步骤自动跳过；中途失败后直接重跑同一命令即可续跑。

## 2. 参数示例

| 需求 | 命令 |
| --- | --- |
| 只装环境、不导出 TensorRT | `bash deploy_yolo.sh --skip-export` |
| YOLOv8 + 检测/姿态/分割三模型 | `bash deploy_yolo.sh --model-family yolov8 --models yolov8n,yolov8n-pose,yolov8n-seg` |
| 中国大陆网络使用官方 PyPI | `bash deploy_yolo.sh --mirror https://pypi.org/simple` |
| 跳过相机权限 | `bash deploy_yolo.sh --skip-camera` |
| conda 换清华 channel 镜像 | `bash deploy_yolo.sh --conda-mirror https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main` |

## 2b. JetPack 6 vs 7（脚本自动识别，无需手动指定）

| JetPack | L4T | Python | torch 来源 |
| --- | --- | --- | --- |
| 6.0–6.2 | 36.x | 3.10 | NVIDIA `nv` wheel：`torch-2.8.0a0+gitba56102` / `torchvision-0.23.0`（Seeed SharePoint，约 900 MB） |
| 7.0+ | 39.x+ | 3.12 | 上游 cu132：`pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132` |

## 3. 安装流程详解

1. **版本门禁**：检查 `uname -m`（须 aarch64）与 L4T 版本（JetPack 6.0+ / L4T 36+）。
   - JetPack 5.x（L4T 35.x）CUDA 11 不满足 torch 2.8 要求，默认拦截；`--force` 可跳过（不建议）。
2. **核心环境**（由 `install_ultralytics.sh` 完成，分 5 个阶段）：
   - `env`：创建 conda 环境（JP6 → `python=3.10`，JP7 → `python=3.12`）；`yolo26` 家族额外 clone `bleaaach/yolov26_jetson` 并复制权重；安装 `libcusparselt0`。
   - `download`：JP6 从 Seeed SharePoint 下载 torch / torchvision wheel（约 900 MB）；JP7 跳过（torch 走 cu132 上游源）。
   - `torch-pre`：JP6 安装 nv wheel + 打 CUDA-NMS 补丁；JP7 执行 `pip install torch torchvision --index-url .../whl/cu132`；均校验 `torch.cuda.is_available()`。
   - `deps`：onnxruntime-gpu（找不到 wheel 时跳过，不影响 TensorRT 推理）、numpy 1.26.0、opencv 4.10.0.84、ultralytics[export]、链接系统 TensorRT（JP6 `/usr/lib/python3.10/...`，JP7 `/usr/lib/python3.12/...`）。
   - `torch-post`：重装 torch（ultralytics 会覆盖）、复打补丁（仅 JP6）、终校验。
3. **相机权限**：`usermod -aG video` + 写入 `/etc/udev/rules.d/99-usb-cameras.rules`（Logitech 046d / 海康 05a3）。
4. **模型与 TensorRT**：自动下载 `.pt`（`yolo26` 权重来自仓库 clone），导出 `.engine`（`half=True, device=0`）。TensorRT 引擎与设备绑定，必须在目标 Jetson 上导出。
5. **校验**：打印 torch / torchvision / ultralytics 版本与 CUDA 可用性。

## 4. 验证命令

```bash
conda activate ultralytics
python3 -c "import torch, torchvision, ultralytics; print(torch.__version__, torch.cuda.is_available(), ultralytics.__version__)"
```

图片推理：

```bash
cd ~/ultralytics_data
yolo predict model=yolo11n.engine source='https://ultralytics.com/images/bus.jpg'
```

USB 摄像头实时推理：

```bash
yolo predict model=yolo11n.engine source=0 show=True
```

## 5. 常见问题（FAQ）

| 问题 | 原因与处理 |
| --- | --- |
| `[STOP] conda not found` | 未安装 conda。安装 Miniconda aarch64 后重跑。 |
| `[STOP] wheel download failed` / `Got HTML response` | （仅 JP6）SharePoint 分享链接过期。手动下载 torch/torchvision wheel 放到 `~/wheels/` 后重跑。 |
| `[STOP] torch.cuda.is_available() = False` | JP6：wheel 损坏，`rm ~/wheels/*.whl` 后重跑；JP7：确认 `python3 -c "import torch; print(torch.__version__, torch.version.cuda)"` 版本匹配（cu132）。 |
| `[WARN] compute capability (CC) 8.7` | （仅 JP7）上游 torch 为 sm_80 构建，可在 Orin (CC 8.7) 运行，提示无害，忽略即可。 |
| `[FAIL] Some checks failed` | 看输出 ✗ 项：多为版本不匹配。可重跑 `--phase torch-post` 修复。 |
| `yolo: command not found` | 未激活环境：`conda activate ultralytics`，或使用 `conda run -n ultralytics yolo ...`。 |
| TensorRT 导出报 GIE 内存不足 | 关闭图形/其他大进程，或 `sudo nvpmodel -m 0 && sudo jetson_clocks` 后再导出。 |
| 摄像头无法打开 | 确认执行过 Step 2（udev 规则），并把当前用户加入 `video` 组后重新登录。 |
| onnxruntime 相关报错 | onnxruntime-gpu wheel 未找到时被跳过（见安装日志）；TensorRT 推理不受影响。 |
| JP7 pip 下载 cu132 超时/慢 | `pip` 直连 pytorch.org 可能慢：可先在能上网机器预下载 cu132 的 `linux_aarch64` torch/torchvision wheel 放入 `~/wheels/` 后重跑（脚本 cu132 分支照常 `pip install` 已缓存的包）。 |

## 5b. 换设备注意事项（同一套流程适用于其他 Jetson）

本技能按 **JetPack / L4T 版本**自动选择 torch 策略，不依赖具体板卡型号。满足 **JetPack 6.0+（L4T 36+）的 aarch64 Jetson** 均可直接按本文档操作，无需改参数。

| 设备 | JetPack | 脚本自动模式 |
| --- | --- | --- |
| Orin 全系（NX / AGX / Nano / Super）| 6.x | wheel 模式（Python 3.10 + Seeed nv wheel）|
| Orin 全系（与本文档同款 JP7）| 7.x | cu132 模式（Python 3.12 + pytorch.org 上游）|
| Xavier NX / AGX（JP6）| 6.x | wheel 模式 |
| TX2 / 旧 Xavier（JP4/5 及更早）| < 6.0 | ❌ 版本门禁拦截，需先升级 JetPack |

换设备时的三个注意点：

1. **内存较小的板卡（如 Orin Nano 4GB）**：TensorRT 引擎导出（`building FP16 engine`）峰值约需 3 GB 内存，4 GB 板卡可能 OOM 中断。对策二选一：
   - 部署时加 `--skip-export`（只装环境不导引擎，推理用 `.pt`）；或
   - 加 swap：`sudo fallocate -l 8G /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile`
2. **网络地址会变**：换设备后由 ICS/DHCP 重新分配 IP，工具里用新 IP 重连即可，其余不变。
3. **TensorRT 引擎与板卡绑定**：`.engine` 只能在本机导出使用；换到另一台 Jetson 后必须重新导出（重跑部署即可，脚本幂等会跳过已完成的软件步骤、仅重新导出引擎）。

## 6. 版本约束速查

- JetPack 6.0–6.2（L4T 36.x）、CUDA 12.x、aarch64 → Python 3.10，torch `2.8.0a0+gitba56102` / torchvision `0.23.0`（nv wheel）。
- JetPack 7.0+（L4T 39.x+）、CUDA 13.x、aarch64 → Python 3.12，上游 cu132 torch/torchvision（NVIDIA 推荐）。
- 公共要求：numpy `1.26.0`、opencv `4.10.0.84`、onnxruntime-gpu `>=1.22`、ultralytics[export]。
- 详细矩阵见 `jetpack_compatibility_matrix.json`。