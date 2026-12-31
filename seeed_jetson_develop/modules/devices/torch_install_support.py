"""Shared torch install profiles for Jetson devices."""
from __future__ import annotations

from dataclasses import dataclass
import re
import shlex


@dataclass(frozen=True)
class TorchProfile:
    id: str
    label: str
    l4t_prefixes: tuple[str, ...]
    python_version: str
    torch_version: str
    torchvision_version: str
    torch_url: str
    torchvision_url: str = ""
    needs_cusparselt: bool = False
    recommended: bool = False


@dataclass(frozen=True)
class TorchTarget:
    id: str
    label: str
    kind: str
    python_version: str
    python_cmd: str
    conda_bin: str = ""
    env_name: str = ""
    installed_torch: str = ""
    installed_torchvision: str = ""
    cuda_available: str = ""


TORCH_PROFILES: tuple[TorchProfile, ...] = (
    TorchProfile(
        id="jp5-2.1",
        label="JetPack 5.x - PyTorch 2.1 / TorchVision 0.16",
        l4t_prefixes=("35.",),
        python_version="3.8",
        torch_version="2.1.0a0+41361538.nv23.06",
        torchvision_version="0.16.2",
        torch_url=(
            "https://developer.download.nvidia.com/compute/redist/jp/v512/pytorch/"
            "torch-2.1.0a0+41361538.nv23.06-cp38-cp38-linux_aarch64.whl"
        ),
    ),
    TorchProfile(
        id="jp5-2.2",
        label="JetPack 5.x - PyTorch 2.2 / TorchVision 0.17 (Seeed wheel)",
        l4t_prefixes=("35.",),
        python_version="3.8",
        torch_version="2.2.x (Seeed wheel)",
        torchvision_version="0.17.2",
        torch_url=(
            "https://seeedstudio88-my.sharepoint.com/:u:/g/personal/"
            "youjiang_yu_seeedstudio88_onmicrosoft_com/"
            "EVSylp0HuEFKigdpEzDlkVoBgmcjcT5StPS2xkzfp8RQVg?e=duoRdR&download=1"
        ),
    ),
    TorchProfile(
        id="jp6-2.5",
        label="JetPack 6.x - PyTorch 2.5 / TorchVision 0.20",
        l4t_prefixes=("36.",),
        python_version="3.10",
        torch_version="2.5.0a0+872d972e41.nv24.08.17622132",
        torchvision_version="0.20.0a0+afc54f7",
        torch_url=(
            "https://developer.download.nvidia.cn/compute/redist/jp/v61/pytorch/"
            "torch-2.5.0a0+872d972e41.nv24.08.17622132-cp310-cp310-linux_aarch64.whl"
        ),
        torchvision_url=(
            "https://github.com/ultralytics/assets/releases/download/v0.0.0/"
            "torchvision-0.20.0a0+afc54f7-cp310-cp310-linux_aarch64.whl"
        ),
        needs_cusparselt=True,
        recommended=True,
    ),
    TorchProfile(
        id="jp6-2.7",
        label="JetPack 6.x - PyTorch 2.7 / TorchVision 0.22 (Seeed wheel)",
        l4t_prefixes=("36.",),
        python_version="3.10",
        torch_version="2.7.x (Seeed wheel)",
        torchvision_version="0.22.0",
        torch_url=(
            "https://seeedstudio88-my.sharepoint.com/:u:/g/personal/"
            "youjiang_yu_seeedstudio88_onmicrosoft_com/"
            "EW2ke8EPcVhGsM2mjCMQOWEBQHRtPMGgAkHOR6hGD-zLjA?e=wPiBzH&download=1"
        ),
        needs_cusparselt=True,
    ),
)


def select_profiles_for_l4t(l4t_release: str) -> list[TorchProfile]:
    """Pick installable profiles for an L4T release string.

    Accepts every shape the device reports: "R36.4.3", "36.4.3", "R36", "36".
    """
    match = re.match(r"\s*[Rr]?\s*(\d+)", l4t_release or "")
    major = match.group(1) if match else ""
    if major == "35":
        return [p for p in TORCH_PROFILES if p.id.startswith("jp5-")]
    if major == "36":
        return [p for p in TORCH_PROFILES if p.id.startswith("jp6-")]
    return list(TORCH_PROFILES)


TORCH_PROBE_SCRIPT = r"""python3 - <<'PY'
import json, os, pathlib, shutil, subprocess

PYCODE = '''import json, sys
result = {"py": "%d.%d" % (sys.version_info[0], sys.version_info[1]),
          "torch": "", "torchvision": "", "cuda": ""}
try:
    import torch
    result["torch"] = getattr(torch, "__version__", "")
    result["cuda"] = str(bool(torch.cuda.is_available()))
except Exception:
    pass
try:
    import torchvision
    result["torchvision"] = getattr(torchvision, "__version__", "")
except Exception:
    pass
print(json.dumps(result))
'''


def probe(exe):
    try:
        p = subprocess.run([exe, "-c", PYCODE], text=True, capture_output=True)
    except Exception:
        return None
    if p.returncode != 0:
        return None
    try:
        return json.loads((p.stdout or p.stderr or "").strip().splitlines()[-1])
    except Exception:
        return None


targets = []
seen_exe = set()
seen_env = set()
conda_bin = ""
for c in ["python3", "python3.8", "python3.9", "python3.10", "python3.11", "python3.12",
          "/usr/bin/python3", "/usr/bin/python3.8", "/usr/bin/python3.10",
          "/usr/local/bin/python3", "/usr/local/bin/python3.8", "/usr/local/bin/python3.10"]:
    exe = c if c.startswith("/") else (shutil.which(c) or "")
    if not exe or not os.path.exists(exe):
        continue
    exe = os.path.realpath(exe)
    if exe in seen_exe:
        continue
    seen_exe.add(exe)
    meta = probe(exe)
    if not meta:
        continue
    targets.append({"id": "python:" + exe,
                    "label": "System " + exe + " (Python " + meta.get("py", "") + ")",
                    "kind": "python",
                    "python_version": meta.get("py", ""),
                    "python_cmd": exe,
                    "installed_torch": meta.get("torch", ""),
                    "installed_torchvision": meta.get("torchvision", ""),
                    "cuda_available": meta.get("cuda", "")})
for c in [shutil.which("conda") or "",
          os.path.expanduser("~/miniconda3/bin/conda"),
          os.path.expanduser("~/anaconda3/bin/conda"),
          os.path.expanduser("~/miniforge3/bin/conda"),
          os.path.expanduser("~/mambaforge/bin/conda"),
          "/opt/conda/bin/conda",
          "/usr/local/conda/bin/conda"]:
    if c and os.path.exists(c):
        conda_bin = c
        break
if conda_bin:
    p = subprocess.run([conda_bin, "env", "list", "--json"], text=True, capture_output=True)
    envs = json.loads(p.stdout or "{}").get("envs", []) if p.returncode == 0 else []
    for env_path in envs:
        env_path = pathlib.Path(env_path)
        env_name = env_path.name
        if env_name in seen_env:
            continue
        exe = env_path / "bin" / "python3"
        if not exe.exists():
            exe = env_path / "bin" / "python"
        if not exe.exists():
            continue
        seen_env.add(env_name)
        meta = probe(str(exe))
        if not meta:
            continue
        targets.append({"id": "conda:" + env_name,
                        "label": "Conda " + env_name + " (Python " + meta.get("py", "") + ")",
                        "kind": "conda",
                        "python_version": meta.get("py", ""),
                        "python_cmd": str(exe),
                        "conda_bin": conda_bin,
                        "env_name": env_name,
                        "installed_torch": meta.get("torch", ""),
                        "installed_torchvision": meta.get("torchvision", ""),
                        "cuda_available": meta.get("cuda", "")})
print(json.dumps({"conda_bin": conda_bin, "targets": targets}))
PY"""


MINIFORGE_INSTALLER_URL = (
    "https://github.com/conda-forge/miniforge/releases/latest/download/"
    "Miniforge3-Linux-aarch64.sh"
)
MINIFORGE_INSTALLER_MIRROR_URL = (
    "https://mirrors.tuna.tsinghua.edu.cn/github-release/conda-forge/miniforge/"
    "LatestRelease/Miniforge3-Linux-aarch64.sh"
)
MINIFORGE_INSTALL_PATH = "$HOME/miniforge3"


def _bootstrap_conda_target(profile: TorchProfile) -> TorchTarget:
    env_name = f"torch-jp-{profile.python_version.replace('.', '')}"
    return TorchTarget(
        id=f"install-miniforge:{env_name}",
        label=f"Install Miniforge + create env {env_name} (Python {profile.python_version})",
        kind="install-miniforge",
        python_version=profile.python_version,
        python_cmd="python3",
        conda_bin=f"{MINIFORGE_INSTALL_PATH}/bin/conda",
        env_name=env_name,
    )


def compatible_targets_for_profile(
    targets: list[TorchTarget],
    profile: TorchProfile,
    conda_bin: str = "",
) -> list[TorchTarget]:
    matched = [t for t in targets if t.python_version == profile.python_version]
    if conda_bin:
        env_name = f"torch-jp-{profile.python_version.replace('.', '')}"
        matched.append(
            TorchTarget(
                id=f"new-conda:{env_name}",
                label=f"Create conda env {env_name} (Python {profile.python_version})",
                kind="new-conda",
                python_version=profile.python_version,
                python_cmd="python3",
                conda_bin=conda_bin,
                env_name=env_name,
            )
        )
    matched.append(_bootstrap_conda_target(profile))
    return matched


def build_install_commands(profile: TorchProfile, target: TorchTarget) -> list[str]:
    cmds = [
        "sudo apt-get -y update",
        "sudo apt-get install -y python3-pip libopenblas-dev libjpeg-dev zlib1g-dev git",
    ]

    if target.kind == "install-miniforge":
        conda_bin = target.conda_bin
        env_name = shlex.quote(target.env_name)
        primary_url = shlex.quote(MINIFORGE_INSTALLER_URL)
        mirror_url = shlex.quote(MINIFORGE_INSTALLER_MIRROR_URL)
        cmds.extend(
            [
                f"test -x {conda_bin} && echo '[skip] Miniforge already installed at {MINIFORGE_INSTALL_PATH}' "
                f"|| (echo '[1/3] Downloading Miniforge installer (~80MB) ...' && "
                f"(wget --progress=dot:mega --tries=3 --timeout=30 {primary_url} -O /tmp/miniforge.sh "
                f"|| (echo '[warn] GitHub download failed, trying TUNA mirror...' && "
                f"wget --progress=dot:mega --tries=3 --timeout=30 {mirror_url} -O /tmp/miniforge.sh)) && "
                f"echo '[2/3] Running Miniforge installer (silent, ~1-2 min) ...' && "
                f"bash /tmp/miniforge.sh -b -p {MINIFORGE_INSTALL_PATH} && "
                f"echo '[3/3] Miniforge installed at {MINIFORGE_INSTALL_PATH}' && "
                f"rm -f /tmp/miniforge.sh)",
                f"echo '[conda] creating env {target.env_name} (python={target.python_version})' && "
                f"({conda_bin} env list | grep -q {env_name} && {conda_bin} env remove -y -n {env_name} || true) && "
                f"{conda_bin} create -y --quiet -n {env_name} python={target.python_version} pip",
            ]
        )
        exec_prefix = f"{conda_bin} run --no-capture-output -n {env_name} "
    elif target.kind == "new-conda":
        conda_bin = shlex.quote(target.conda_bin)
        env_name = shlex.quote(target.env_name)
        cmds.append(
            f"echo '[conda] creating env {target.env_name} (python={target.python_version})' && "
            f"{conda_bin} create -y -n {env_name} python={target.python_version}"
        )
        exec_prefix = f"{conda_bin} run --no-capture-output -n {env_name} "
    elif target.kind == "conda":
        conda_bin = shlex.quote(target.conda_bin)
        env_name = shlex.quote(target.env_name)
        exec_prefix = f"{conda_bin} run --no-capture-output -n {env_name} "
    else:
        exec_prefix = ""

    python_cmd = shlex.quote(target.python_cmd)
    pip_cmd = f"{exec_prefix}{python_cmd} -m pip"

    if profile.needs_cusparselt:
        cmds.extend(
            [
                "echo '[cusparselt] downloading installer ...' && "
                "wget --progress=dot:mega --tries=3 --timeout=30 "
                "https://developer.download.nvidia.com/compute/cusparselt/0.7.1/local_installers/"
                "cusparselt-local-tegra-repo-ubuntu2204-0.7.1_1.0-1_arm64.deb -O /tmp/cusparselt.deb",
                "sudo dpkg -i /tmp/cusparselt.deb",
                "sudo cp /var/cusparselt-local-tegra-repo-ubuntu2204-0.7.1/cusparselt-*-keyring.gpg /usr/share/keyrings/",
                "sudo apt-get update -qq",
                "sudo apt-get -y install libcusparselt0 libcusparselt-dev",
            ]
        )

    cmds.extend(
        [
            f"{pip_cmd} install --upgrade pip setuptools wheel",
            f"{pip_cmd} install --no-cache-dir numpy==1.26.1",
            f"{pip_cmd} install --no-cache-dir {profile.torch_url}",
        ]
    )
    if profile.torchvision_url:
        cmds.append(f"{pip_cmd} install --no-cache-dir {profile.torchvision_url}")
    else:
        cmds.append(f"{pip_cmd} install --no-cache-dir --no-deps torchvision=={profile.torchvision_version}")
    cmds.append(
        f"{exec_prefix}{python_cmd} -c \"import torch, torchvision; "
        "print('CUDA:', torch.cuda.is_available()); "
        "print('Torch:', torch.__version__); "
        "print('TorchVision:', torchvision.__version__)\""
    )
    return cmds
