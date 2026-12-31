"""Regression tests for the backup page one-click environment prepare.

Covers the L4T version extraction (>= 36.0.0, dedup, descending) and the
command/environment construction of both background-script threads. Pure
logic only — no QApplication / widget instantiation.
"""
from __future__ import annotations

import pytest

from seeed_jetson_develop.modules.backup_restore import page as page_mod
from seeed_jetson_develop.modules.backup_restore.thread import (
    BackupRestoreThread,
    PrepareThread,
)


def test_load_versions_filters_below_35_dedupes_sorts_desc(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """l4t 字段提取纯版本号: <35 剔除(GMSL 注记不影响)、去重、降序。"""
    monkeypatch.setattr(
        page_mod,
        "load_json_data",
        lambda name, default=None: [
            {"l4t": "36.4.3 (GMSL✅)"},
            {"l4t": "39.2.0"},
            {"l4t": "36.4.3"},          # 重复 → 合并
            {"l4t": "35.5.0"},
            {"l4t": "36.4.0"},
            {"l4t": "38.4.0"},
            "not-a-dict",               # 脏数据 → 忽略
        ],
    )
    assert page_mod.BackupRestorePage._load_versions() == [
        "39.2.0",
        "38.4.0",
        "36.4.3",
        "36.4.0",
        "35.5.0",
    ]


def test_load_versions_handles_empty_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """数据缺失/为空时返回空列表, 页面落入「无可用版本」守卫。"""
    monkeypatch.setattr(page_mod, "load_json_data", lambda name, default=None: None)
    assert page_mod.BackupRestorePage._load_versions() == []

    monkeypatch.setattr(page_mod, "load_json_data", lambda name, default=None: [])
    assert page_mod.BackupRestorePage._load_versions() == []


def test_prepare_thread_cmd_minimal_with_sudo() -> None:
    """准备线程: bash <script> R<ver> --root <root> --minimal + SUDO_PASS 透传。"""
    th = PrepareThread("setup.sh", "36.4.3", "/tmp/root", sudo_pass="pw")
    assert th._build_cmd() == [
        "bash", "setup.sh", "R36.4.3", "--root", "/tmp/root", "--minimal",
    ]
    env = th._build_env()
    assert env["SUDO_PASS"] == "pw"


def test_prepare_thread_no_sudo_and_non_minimal() -> None:
    """无密码时不注入 SUDO_PASS; minimal=False 时不加 --minimal。"""
    th = PrepareThread("setup.sh", "36.4.3", "/tmp/root")
    assert "SUDO_PASS" not in th._build_env()

    th2 = PrepareThread("setup.sh", "36.4.3", "/tmp/root", minimal=False)
    assert th2._build_cmd() == ["bash", "setup.sh", "R36.4.3", "--root", "/tmp/root"]


def test_backup_thread_cmd_and_env_regression() -> None:
    """备份线程: 模式旗标/-b|-r/--wait-apx 与 L4T_DIR/EXTERNAL_DEVICE/SUDO_PASS。"""
    th = BackupRestoreThread(
        "br.sh", "backup", "recomputer-orin-j401", "/tmp/l4t",
        device="nvme0n1", wait_apx=True, sudo_pass="pw",
    )
    assert th._build_cmd() == [
        "bash", "br.sh", "-b", "recomputer-orin-j401", "--wait-apx",
    ]
    env = th._build_env()
    assert env["L4T_DIR"] == "/tmp/l4t"
    assert env["EXTERNAL_DEVICE"] == "nvme0n1"
    assert env["SUDO_PASS"] == "pw"

    th2 = BackupRestoreThread("br.sh", "restore", "seeed-test", "/tmp/l4t")
    assert th2._build_cmd() == ["bash", "br.sh", "-r", "seeed-test"]
    assert "SUDO_PASS" not in th2._build_env()


def test_massflash_thread_cmd() -> None:
    """massflash 打包线程: 用 -m 旗标 + 环境变量透传 (与 backup 同一执行通道)。"""
    th = BackupRestoreThread(
        "br.sh", "massflash", "recomputer-orin-j401", "/tmp/l4t",
        device="nvme0n1", wait_apx=True, sudo_pass="pw",
    )
    assert th._build_cmd() == [
        "bash", "br.sh", "-m", "recomputer-orin-j401", "--wait-apx",
    ]
    env = th._build_env()
    assert env["L4T_DIR"] == "/tmp/l4t"
    assert env["EXTERNAL_DEVICE"] == "nvme0n1"
    assert env["SUDO_PASS"] == "pw"


def test_cleanup_thread_cmd() -> None:
    """清理中间产物线程: --cleanup 旗标; 无需设备/备份源, 不注入 EXTERNAL_DEVICE 语义外依赖。"""
    th = BackupRestoreThread(
        "br.sh", "cleanup", "recomputer-orin-j401", "/tmp/l4t", sudo_pass="pw",
    )
    assert th._build_cmd() == [
        "bash", "br.sh", "--cleanup", "recomputer-orin-j401",
    ]
    env = th._build_env()
    assert env["L4T_DIR"] == "/tmp/l4t"
    assert env["SUDO_PASS"] == "pw"

    th2 = BackupRestoreThread("br.sh", "cleanup", "seeed-test", "/tmp/l4t")
    assert th2._build_cmd() == ["bash", "br.sh", "--cleanup", "seeed-test"]
    assert "SUDO_PASS" not in th2._build_env()


def test_is_valid_l4t_dir_rejects_empty_or_non_exec_tool(tmp_path) -> None:
    """环境校验与 wrapper 的 -x 预检一致: 0 字节 / 不可执行工具树判为无效。

    回归: 空壳树 (0 字节 l4t_backup_restore.sh) 此前 is_file() 即通过,
    UI 显示「环境就绪」但运行时才报 backup_restore 工具缺失。
    """
    from seeed_jetson_develop.modules.backup_restore.thread import (
        BACKUP_TOOL_REL,
        is_valid_l4t_dir,
    )

    tree = tmp_path / "Linux_for_Tegra"
    tool = tree / BACKUP_TOOL_REL
    tool.parent.mkdir(parents=True)

    # 0 字节占位: 无效
    tool.write_bytes(b"")
    assert not is_valid_l4t_dir(tree)

    # 非空但不可执行: 无效
    tool.write_bytes(b"#!/usr/bin/env bash\necho hi\n")
    tool.chmod(0o644)
    assert not is_valid_l4t_dir(tree)

    # 非空且可执行: 有效
    tool.chmod(0o755)
    assert is_valid_l4t_dir(tree)

    # promo SIM 桩 (echo + exit 0, 不真备份): 无效
    tool.write_bytes(b"#!/usr/bin/env bash\n# SIMULATION stub - promo video only.\necho '[SIM] l4t_backup_restore.sh stub' >&2\nexit 0\n")
    tool.chmod(0o755)
    assert not is_valid_l4t_dir(tree)

    # 工具缺失 / 目录不存在: 无效
    assert not is_valid_l4t_dir(tmp_path / "missing")


def test_has_backup_images_uses_map_and_any_image(tmp_path) -> None:
    """备份产物完整性 = nvpartitionmap.txt + ≥1 镜像 (官方产物无 system.img)。

    回归: 页面与 wrapper 曾要求 images/system.img, 但 l4t_backup_restore.sh
    实际生成 nvme0n1pX_bak.img / nvme0n1p1.tar.zst / QSPI0.img, 导致真机
    备份完成后「打包 BSP」仍报备份产物不完整。
    """
    from seeed_jetson_develop.modules.backup_restore.page import BackupRestorePage

    images = tmp_path / "tools" / "backup_restore" / "images"
    images.mkdir(parents=True)

    # 只有 map、无镜像: 不完整
    (images / "nvpartitionmap.txt").write_text(
        "board_spec,3767-301-0003-H.1-1-1-recomputer-orin-j401-\n"
        "nvme0n1_gptmbr.img,gpt_1,0,40,,deadbeef\n"
    )
    page = BackupRestorePage.__new__(BackupRestorePage)
    page._l4t_dir = str(tmp_path)
    assert not page._has_backup_images()

    # map + 官方命名镜像 (nvme0n1p1.tar.zst): 完整, 无需 system.img
    (images / "nvme0n1p1.tar.zst").write_bytes(b"\0" * 10)
    assert page._has_backup_images()

    # 目录不存在 / 未配置: 不完整
    page._l4t_dir = str(tmp_path / "missing")
    assert not page._has_backup_images()