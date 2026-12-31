#!/usr/bin/env python3
"""Capture every main-window page as a PNG (offscreen), in a chosen UI language.

Usage:  python3 scripts/promo/capture_pages.py en /tmp/shots_en
        python3 scripts/promo/capture_pages.py zh-CN /tmp/shots_zh
"""
import os
import sys
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false")

LANG = sys.argv[1] if len(sys.argv) > 1 else "en"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else f"/tmp/shots_{LANG}")
OUT.mkdir(parents=True, exist_ok=True)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Force the UI language without touching the user's saved config.
import seeed_jetson_develop.gui.i18n as i18n
i18n.get_language = lambda: LANG
i18n._get_config_language = lambda: LANG

from PyQt6.QtWidgets import QApplication
app = QApplication([])

from seeed_jetson_develop.gui.theme import apply_app_theme
from seeed_jetson_develop.gui.main_window_v2 import MainWindowV2

apply_app_theme()


def pump(seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


win = MainWindowV2()
win.resize(1680, 1050)
win.show()
pump(2.0)

names = ["flash", "remote", "devices", "apps", "skills", "agent", "ota", "backup", "community"]
for idx, name in enumerate(names):
    try:
        win._set_page(idx)
    except Exception as exc:
        print(f"{idx} {name}: set_page failed: {exc}", flush=True)
        continue
    pump(2.5)
    pm = win.grab()
    path = OUT / f"{idx:02d}_{name}.png"
    pm.save(str(path))
    print(f"{idx} {name}: {pm.width()}x{pm.height()} -> {path}", flush=True)

app.quit()
