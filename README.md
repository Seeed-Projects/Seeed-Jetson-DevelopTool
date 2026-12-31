# Seeed Jetson Develop Tool

**Stop juggling a dozen terminal commands to flash, connect, and deploy on NVIDIA Jetson.** Seeed Jetson Develop Tool is an all-in-one desktop GUI that covers the entire Jetson bring-up and development workflow: one-click JetPack/L4T firmware flashing, first-boot setup, SSH remote development, device diagnostics, an app market for edge AI demos (YOLO, LLM, RAG, robotics, ROS), AI agent skills (Claude/Codex/OpenClaw), OTA updates, and full-disk backup — built for Seeed reComputer, reServer, and NVIDIA Jetson Orin / Xavier NX devices.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-lightgrey.svg)]()
[![PyPI Downloads](https://static.pepy.tech/badge/seeed-jetson-developer)](https://pepy.tech/project/seeed-jetson-developer)
[![PyPI Downloads / month](https://static.pepy.tech/badge/seeed-jetson-developer/month)](https://pepy.tech/project/seeed-jetson-developer)

[中文文档](https://github.com/Seeed-Projects/Seeed-Jetson-DevelopTool/blob/main/README_zh.md)

![UI Preview](https://raw.githubusercontent.com/Seeed-Projects/Seeed-Jetson-DevelopTool/main/assets/Reference-UI.png)

## Demo Video

Click the image below to watch the usage video on YouTube:

[![Seeed Jetson Develop Tool Usage Demo](https://img.youtube.com/vi/SjXyQ3abxms/0.jpg)](https://www.youtube.com/watch?v=SjXyQ3abxms)

## What It Does

| Module | Purpose |
| --- | --- |
| Flash Center | Select a Seeed Jetson model and L4T version, download BSP packages, verify SHA256, extract, detect Recovery mode, and flash firmware. |
| Remote Connection | Connect to a Jetson over SSH, scan LAN hosts, open a terminal, configure first-boot serial setup, and share the PC network with Jetson. |
| Device Manager | Collect Jetson system information, run diagnostics, check peripherals, and install compatible PyTorch profiles. |
| App Market | Install and run Jetson applications and examples such as Jupyter Lab, Node-RED, jtop, YOLO/GMSL demos, Depth Anything, LLM, RAG, audio, and robotics examples. |
| Skills Center | Browse and install OpenClaw, Claude, and Codex-style skills for Jetson deployment, troubleshooting, AI, CV, robotics, networking, and system tuning. |
| OTA Update | Run supported JetPack/L4T OTA upgrade paths through a guided four-step workflow. |
| Backup & Restore | Create a full-disk backup of the connected Jetson NVMe (over USB) or restore from a previous image, with auto board discovery, APX wait, disk/NFS pre-checks, and SHA256 verification. One-click in-app preparation downloads and assembles the BSP (version + workspace; kernel sources/toolchain skipped). |
| Community | Open Seeed Wiki, forum, GitHub, video resources, NVIDIA NGC, Hugging Face, and product purchase links. |

The current command-line entry point launches the GUI. Product selection, flashing, OTA, app install, and skills workflows are handled from the desktop client.

## Requirements

- Python 3.8 or newer.
- A graphical desktop environment for the PyQt6 GUI (via qtpy).
- Ubuntu 20.04 / 22.04 / 24.04 is recommended for firmware flashing.
- Windows is supported for the GUI and includes WSL2 + usbipd assisted flashing, but native Ubuntu is still the most reliable flashing host.
- SSH access to the Jetson is required for remote development, app installation, skills installation, diagnostics over network, and OTA.
- Internet access is required when downloading BSP packages, apps, skills dependencies, OTA payloads, or refreshing BSP metadata.

Python dependencies are declared in `pyproject.toml` and include qtpy + PyQt6, paramiko, requests, pyserial, pyte, rich, tqdm, click, and anthropic.

## Install

Install the packaged client:

```bash
pip install seeed-jetson-developer
seeed-jetson-developer
```

Install from source:

```bash
git clone https://github.com/Seeed-Projects/Seeed-Jetson-DevelopTool.git
cd Seeed-Jetson-DevelopTool
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
seeed-jetson-developer
```

Run directly from the repository:

```bash
python3 run_v2.py
```

Useful debug option:

```bash
python3 run_v2.py --debug-console
```

## Recommended Workflow

1. Open **Flash Center** and select the target product and L4T version.
2. Download and extract the BSP package. Existing firmware archives are reused from the local cache when possible.
3. Follow the built-in Recovery guide for the selected device, then click **Detect Device**.
4. Start flashing. On Linux the tool runs the NVIDIA initrd massflash workflow; on Windows it guides the WSL2 + usbipd flow.
5. After flashing, use **Jetson Initialization** in the Remote page to complete first boot through serial if needed.
6. Connect over SSH, then use Device Manager, App Market, Skills, Remote Desktop, Jupyter, VS Code Server, or OTA as needed.

## Main Features

### Flashing

- Model and L4T matching based on bundled BSP metadata.
- Runtime BSP metadata refresh from the Seeed Wiki repository when network is available.
- Firmware download with resume support, multi-part download when possible, SHA256 verification, and archive extraction.
- Recovery-mode device detection for NVIDIA APX USB IDs.
- Built-in Recovery guides with required cable, operation steps, USB IDs, and reference images.
- Local cache controls for downloaded archives and extracted work directories.
- Windows flashing helper for WSL2, usbipd-win, USB attach, WSL extraction, and flashing.

Firmware archives are stored under:

```text
~/jetson_firmware
```

### Remote Development

- SSH connection with username, password, sudo password, and key-auth support.
- LAN SSH host scan.
- Built-in terminal entry.
- VS Code Remote SSH guide.
- One-click code-server deployment for browser-based VS Code.
- Jupyter Lab install and launch on Jetson.
- Remote Desktop deployment using VNC/noVNC, including headless Xvfb fallback.
- PC network sharing with gateway/DNS/proxy setup.
- Serial Jetson initialization and serial network configuration.
- AI agent installation for Claude Code CLI, Codex CLI, and OpenClaw.

### Device Manager

- Collects device information such as model, L4T/JetPack, kernel, disk, memory, and network status.
- Runs quick checks for network, PyTorch/CUDA, Docker, jtop, camera, and disk.
- Checks common peripherals such as USB Wi-Fi, 5G modules, Bluetooth, NVMe, video devices, and HDMI.
- Provides compatibility-aware PyTorch installation commands for detected JetPack/L4T and Python environments.

### App Market

The App Market loads built-in apps and generated Jetson examples. It can run locally on a Jetson or remotely through the active SSH connection.

Included categories cover:

- Development tools: jtop, Jupyter Lab, Node-RED, browser tooling.
- Computer vision: YOLO, DeepStream-style workflows, GMSL demos, Depth Anything.
- LLM and GenAI: local model demos, RAG/vector database examples, Llama/Qwen/LLaVA-style examples.
- Audio and speech examples.
- Robotics and ROS examples.

### Skills Center

The client bundles skill libraries in multiple formats:

- OpenClaw skills: `skills/openclaw/`
- Claude skills: `skills/claude/`
- Codex skills: `skills/codex/`

Skills are grouped by topic and can be installed to a connected Jetson through SFTP. They cover flashing, JetPack setup, PyTorch, Docker, cameras, VNC, OTA, USB Wi-Fi, LLMs, CV demos, robotics workflows, and system troubleshooting.

### OTA Update

The OTA page provides a guided workflow:

1. Select a supported product.
2. Connect over SSH and detect the current JetPack/L4T release.
3. Match an available OTA path and download payloads.
4. Transfer files, run pre-checks, execute OTA, and handle reboot.

Current bundled OTA paths target supported JetPack 5.1.3 / L4T 35.5.0 to JetPack 6.2 / L4T 36.4.3 upgrades for selected J401, J301, reServer, Industrial, and Orin Nano Dev Kit variants. The exact available paths are shown in the client.

## Supported Hardware

The bundled BSP metadata currently includes 30+ product entries across these families:

- reComputer Super, Mini, Robotics, Classic, and Industrial
- reServer Industrial
- reComputer / reServer J501 AGX Orin carrier variants
- NVIDIA Jetson Orin Nano Developer Kit Super
- Xavier NX based J201 Industrial variants

Available L4T versions are read from `seeed_jetson_develop/data/l4t_data.json` and can be refreshed at runtime from the Seeed Wiki data source, so the client UI is the source of truth for the exact model and version combinations.

## Runtime Files

| Path | Purpose |
| --- | --- |
| `~/.cache/seeed-jetson/app.log` | GUI startup and runtime log. |
| `~/jetson_firmware` | Downloaded and extracted BSP firmware packages. |
| `~/.cache/seeed-jetson-develop/data` | Refreshed BSP metadata cache. |
| `~/.cache/seeed-jetson/ota` | OTA payload and tools cache. |

## Troubleshooting

### GUI does not start on Linux

Check that a desktop session is available:

```bash
echo $DISPLAY
```

If running in a headless or constrained X11 session, install Xvfb:

```bash
sudo apt install xvfb
```

The launcher writes details to `~/.cache/seeed-jetson/app.log`.

### Recovery device is not detected

- Use a data-capable USB cable.
- Put the Jetson into Recovery mode using the guide shown for the selected product.
- On Linux, check `lsusb` for an NVIDIA device such as `0955:7323`, `0955:7423`, `0955:7523`, `0955:7623`, or `0955:7023`.
- On Windows, ensure WSL2 and usbipd-win are available and allow the USB attach prompt.

### Windows installer stops while downloading Python

The 0.2.0 setup executable `seeed-jetson-install-windows.exe` downloads the Python installer through its own bundled Python TLS stack, so machines with an outdated root-certificate store or a TLS-inspecting proxy stop with:

```text
[ERROR] Failed to download the Python installer: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate>
```

That executable's builder was removed from the repository, so it cannot be rebuilt: use the PowerShell installer, which now installs Python by itself.

```powershell
powershell -ExecutionPolicy Bypass -File seeed-jetson-install-windows.ps1
```

- No Python 3.8+? The script downloads `python-3.11.9-amd64.exe`, verifies the pinned SHA256 with `Get-FileHash`, installs it silently per-user, then re-probes `%LOCALAPPDATA%\Programs\Python\Python31x` (a silent install does not refresh this session's PATH).
- The download uses `Invoke-WebRequest` (Windows trust store + system proxy) and falls back to the built-in `curl.exe`; neither goes through the TLS stack that fails above.
- Offline or blocked: fetch the installer yourself and hand it over with `-PythonInstallerPath C:\Users\me\Downloads\python-3.11.9-amd64.exe`.
- Corporate proxy: `netsh winhttp set proxy proxyhost:port` (or *Internet Options > Connections > LAN settings*), then re-run.

### Installer leaves processes behind / shows nothing on restart

`seeed-jetson-install-windows.exe` holds a single-instance mutex (`Local\SeeedJetsonDevelopInstaller`). If a previous run was closed with the window hidden, was started from a remote shell, or its GUI never appeared, the process keeps running and every later launch silently does nothing. Clean up and retry from a normal desktop session:

```powershell
tasklist /v /fi "imagename eq seeed-jetson-install-windows.exe"
taskkill /im seeed-jetson-install-windows.exe /f
```

Each extracted run also leaves a `%TEMP%\_MEI*` folder; delete those to reclaim disk space. A launch from an SSH/service session (session 0) has no visible desktop: the window never maps, so start the installer by double-clicking it, or through an interactive scheduled task while the user is logged on. Prefer `seeed-jetson-install-windows.ps1`, which runs in the console and prints its progress.

### Extracted folder does not match the selected model

The archive's top-level directory is named after the carrier board, not the SKU: `mfi_recomputer-mini-orin-nano-8g-j30-6.2-36.4.3.tar.gz` extracts to `mfi_recomputer-orin-j40mini`, because reComputer mini J30 and J40 share one carrier BSP. The download and extraction steps resolve the directory by content, so a different folder name is not a wrong download.

### Remote tools are disabled

Remote tools require an active SSH connection. Open **Remote Connection**, enter the Jetson IP, username, and password, then connect before using Jupyter, VS Code Server, Remote Desktop, App Market remote install, Skills install, or OTA.

### App or skill installation fails

Most install actions run on the Jetson. Confirm that the Jetson has internet access, enough disk space, and working DNS. If needed, use **PC Network Share** from the Remote page.

## Development

Run from source during development:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python3 run_v2.py
```

Run tests:

```bash
pytest
```

Project layout:

```text
seeed_jetson_develop/
  gui/                 Qt main window, theme, i18n, widgets (via qtpy + PyQt6)
  modules/flash/       Flash page and flash thread
  modules/remote/      SSH, serial init, VNC/noVNC, network sharing
  modules/devices/     Diagnostics and PyTorch install support
  modules/apps/        App Market registry and installer
  modules/skills/      Skill scanner, grouping, installer
  modules/ota/         OTA wizard and execution thread
  data/                BSP, product image, and Recovery metadata
  skills/              Bundled OpenClaw, Claude, and Codex skill libraries
```

## Links

- Seeed Wiki: https://wiki.seeedstudio.com/
- Seeed Forum: https://forum.seeedstudio.com/
- Seeed GitHub: https://github.com/Seeed-Studio
- NVIDIA NGC: https://catalog.ngc.nvidia.com/
- Hugging Face: https://huggingface.co/

### PyPI Downloads Trend

[![PyPI Downloads Trend](https://raw.githubusercontent.com/Seeed-Projects/Seeed-Jetson-DevelopTool/main/assets/downloads-chart.svg)](https://pepy.tech/project/seeed-jetson-developer)

## License

MIT
