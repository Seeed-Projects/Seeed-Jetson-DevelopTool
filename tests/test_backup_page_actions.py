"""Backup 页交互回归测试 — 按钮/勾选/弹窗路由。

覆盖曾出过的真实 bug:
- 打包后多弹一个"是否删除镜像"对话框, 用户误点导致镜像被删 (已移除)
- 列表打包与向导打包的 clean_after 必须一致路由到线程
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qtpy.QtWidgets import QApplication, QMessageBox

import seeed_jetson_develop.modules.backup_restore.page as pg


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv)
    yield inst


@pytest.fixture()
def page(app, tmp_path):
    """构造页面 + 一棵最小的有效 L4T 树 (含一个备份集)。"""
    l4t = tmp_path / "Linux_for_Tegra"
    (l4t / "tools/backup_restore").mkdir(parents=True)
    tool = l4t / "tools/backup_restore/l4t_backup_restore.sh"
    tool.write_text("#!/bin/bash\necho real\n")
    tool.chmod(0o755)
    (l4t / "recomputer-orin-j401.conf").touch()
    (l4t / "tools/kernel_flash").mkdir()
    (l4t / "tools/kernel_flash/l4t_initrd_flash.sh").touch()
    (l4t / "bootloader").mkdir()
    img = l4t / "tools/backup_restore/images"
    img.mkdir()
    (img / "nvpartitionmap.txt").write_text(
        "board_spec,Seeed recomputer-orin-j401 nvme0n1 4096\n")
    (img / "nvme0n1p1.tar.zst").write_bytes(b"x" * 128)

    # 标记「已编译 Seeed 内核」: 打包入口据此跳过内核询问弹窗
    (l4t / ".seeed_kernel_built").write_text("built\n")

    p = pg.BackupRestorePage()
    p.show()
    p._device_in_recovery = lambda: True  # 不依赖真实设备
    p._set_l4t_dir(str(l4t))
    p._refresh_backup_sets()
    app.processEvents()
    yield p
    p.close()


def _stub_thread(monkeypatch) -> dict:
    """用假线程捕获 BackupRestoreThread 构造参数。"""
    captured: dict = {}

    class FakeThread:
        log = type("S", (), {"connect": lambda *a: None})()
        progress = type("S", (), {"connect": lambda *a: None})()
        done = type("S", (), {"connect": lambda *a: None})()

        def __init__(self, **kw):
            captured.update(kw)

        def start(self):
            pass

        def isRunning(self):
            return False

    monkeypatch.setattr(pg, "BackupRestoreThread", FakeThread)
    monkeypatch.setattr(pg, "_show_warning", lambda *a, **k: None)
    monkeypatch.setattr(pg, "_show_error", lambda *a, **k: None)
    monkeypatch.setattr(pg, "_show_info", lambda *a, **k: None)
    return captured


def test_checkbox_controls_clean_after(page, monkeypatch):
    """向导第 3 步勾选框: 未勾 → clean_after=False; 勾选 → True。"""
    captured = _stub_thread(monkeypatch)
    agent = page._clean_after_cb

    agent.setChecked(False)
    page._start("massflash")
    assert captured["clean_after"] is False

    agent.setChecked(True)
    page._start("massflash")
    assert captured["clean_after"] is True


def test_list_package_dialog_routes_clean_after(page, monkeypatch):
    """列表行 [打包BSP] 弹窗: 选否 → 保留 (False); 选是 → 清理 (True)。"""
    captured = _stub_thread(monkeypatch)
    img_dir = page._images_dir()

    monkeypatch.setattr(pg, "_ask_question", lambda *a, **k: QMessageBox.No)
    page._select_set_and_package(img_dir, "label")
    assert captured["clean_after"] is False

    monkeypatch.setattr(pg, "_ask_question", lambda *a, **k: QMessageBox.Yes)
    page._select_set_and_package(img_dir, "label")
    assert captured["clean_after"] is True


def test_no_second_dialog_after_massflash(page, monkeypatch):
    """回归: massflash 完成后不得再弹"是否删除镜像"对话框 (曾误删镜像)。"""
    asked: list[str] = []

    def fake_ask(parent, title, text, **kw):
        asked.append(title)
        return QMessageBox.No

    monkeypatch.setattr(pg, "_ask_question", fake_ask)
    monkeypatch.setattr(pg, "_show_info", lambda *a, **k: None)
    monkeypatch.setattr(pg, "_show_error", lambda *a, **k: None)
    monkeypatch.setattr(pg, "_show_warning", lambda *a, **k: None)

    page._on_finished("massflash", True, "exit=0")
    assert asked == [], f"massflash 完成后不应弹任何询问框, 实际: {asked}"


def test_delete_confirm_no_keeps_files(page, monkeypatch):
    """[删除] 选否 → 备份集文件必须原样保留。"""
    monkeypatch.setattr(pg, "_ask_question", lambda *a, **k: QMessageBox.No)
    monkeypatch.setattr(pg, "Toast", type("T", (), {"info": staticmethod(lambda *a, **k: None)}))
    img_dir = Path(page._images_dir())
    before = sorted(p.name for p in img_dir.iterdir())

    page._delete_backup_set(str(img_dir))

    after = sorted(p.name for p in img_dir.iterdir())
    assert before == after


def test_row_buttons_trigger_correct_modes(page, monkeypatch):
    """列表行按钮 → 正确 mode: 还原→restore, 打包→massflash。"""
    captured = _stub_thread(monkeypatch)
    img_dir = page._images_dir()

    # 还原有二次确认: 选 Yes 才会真正启动
    monkeypatch.setattr(pg, "_ask_question", lambda *a, **k: QMessageBox.Yes)
    page._select_set_and_restore(img_dir)
    assert captured["mode"] == "restore"

    page._select_set_and_package(img_dir, "label")
    assert captured["mode"] == "massflash"

def test_package_offers_kernel_build_when_missing(page, monkeypatch, tmp_path):
    """未编译 Seeed 内核时: 打包先弹三选一; 选「先编译」→ 向导页 + 日志展开 + build_kernel=True。"""
    stamp = Path(page._l4t_dir) / ".seeed_kernel_built"
    stamp.unlink(missing_ok=True)

    class FakeMsg:
        def __init__(self, *a, **k):
            self._btns = []

        def addButton(self, text, role=None):
            b = type("B", (), {"text": lambda s, t=text: t})()
            self._btns.append(b)
            return b

        def exec_(self):
            self._clicked = self._btns[0]  # 先编译再打包

        def clickedButton(self):
            return self._clicked

    monkeypatch.setattr(pg, "_create_themed_message_box", lambda *a, **k: FakeMsg())
    started = []
    monkeypatch.setattr(page, "_start_prepare", lambda build_kernel=None: started.append(build_kernel))

    page._select_set_and_package(page._images_dir() or "", "label")

    assert started == [True], f"应先触发编译再打包, 实际: {started}"
    assert page._pending_package is not None
    assert page._page_stack.currentIndex() == 1, "必须切到向导页展示进度/日志"
