#!/usr/bin/env python3
"""Build feature-forward promo images from real app screenshots.

Deterministic text (Pillow + Noto Sans CJK) so module names stay correct; the
screenshots are captured from the running app by capture_pages.py, not generated
by an image model.

Usage:  python3 scripts/promo/make_promo.py <shots_dir> <out_dir> [en|zh]
e.g.    python3 scripts/promo/capture_pages.py en /tmp/shots_en
        python3 scripts/promo/make_promo.py /tmp/shots_en assets/promo en
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Design tokens (design.md / gui/theme.py)
BG_DEEP = (10, 15, 23)        # C_BG_DEEP  #0A0F17
BG = (15, 22, 32)             # C_BG       #0F1620
CARD = (25, 35, 51)           # C_CARD     #192333
CARD_LIGHT = (30, 43, 60)     # C_CARD_LIGHT #1E2B3C
GREEN = (141, 194, 31)        # C_GREEN    #8DC21F
GREEN_DIM = (107, 163, 15)    # C_GREEN_DIM
CYAN = (35, 180, 210)         # app icon accent #23B4D2
TEXT = (244, 248, 252)        # C_TEXT
TEXT2 = (184, 204, 220)       # C_TEXT2
TEXT3 = (138, 158, 174)       # C_TEXT3

ROOT = Path(__file__).resolve().parents[2]
ICON = ROOT / "assets" / "seeed-jetson-develop-icon.png"
FONT_DIR = "/usr/share/fonts/opentype/noto"
F_REG = f"{FONT_DIR}/NotoSansCJK-Regular.ttc"
F_MED = f"{FONT_DIR}/NotoSansCJK-Medium.ttc"
F_BOLD = f"{FONT_DIR}/NotoSansCJK-Bold.ttc"

LANG = sys.argv[3] if len(sys.argv) > 3 else "en"

SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots_en")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/promo2")
OUT.mkdir(parents=True, exist_ok=True)

COPY = {
    "en": {
        "subtitle": "One desktop app for the entire Jetson workflow",
        "grid_subtitle": "Flash · Connect · Diagnose · Deploy · Update — in one desktop GUI",
        "features": [
            ("Flash Center", "One-click JetPack / L4T flash, SHA256 verify, built-in recovery guide"),
            ("Remote Development", "SSH terminal, Jupyter, code-server, VNC, serial first-boot setup"),
            ("Device Manager", "System info, diagnostics, peripheral checks, PyTorch install"),
            ("App Market", "YOLO, LLM, RAG and robotics demos installed and run for you"),
            ("Skills Center", "Claude / Codex / OpenClaw skill packs pushed to the Jetson"),
            ("AI Agent", "Drive Claude / Codex CLI from the desktop to operate the device"),
            ("OTA & Backup", "Guided JetPack upgrade, full NVMe image backup and restore"),
            ("Community", "Wiki, forum, GitHub, NGC and Hugging Face in one click"),
        ],
        "grid": [
            ("00_flash", "Flash Center", "Model + L4T match, download, verify, detect APX, flash"),
            ("01_remote", "Remote Development", "SSH, terminal, Jupyter, VS Code, VNC, network share"),
            ("02_devices", "Device Manager", "Diagnostics, peripherals, PyTorch profiles"),
            ("03_apps", "App Market", "Edge AI demos: YOLO, LLM, RAG, robotics"),
            ("04_skills", "Skills Center", "Skill libraries deployed over SFTP"),
            ("05_agent", "AI Agent", "Claude / Codex / OpenClaw driven from the GUI"),
            ("06_ota", "OTA Update", "Guided 4-step JetPack upgrade path"),
            ("07_backup", "Backup & Restore", "Full NVMe image, SHA256 verified"),
            ("08_community", "Community", "Wiki, forum, GitHub, NGC, Hugging Face"),
        ],
        "thumbs": [("03_apps", "App Market"), ("04_skills", "Skills Center"), ("06_ota", "OTA Update")],
    },
    "zh": {
        "subtitle": "一个桌面客户端，覆盖 Jetson 全流程",
        "grid_subtitle": "烧录 · 连接 · 诊断 · 部署 · 升级，一个桌面 GUI 全搞定",
        "features": [
            ("烧录中心", "一键烧录 JetPack / L4T，SHA256 校验，内置 Recovery 引导"),
            ("远程开发", "SSH 终端、Jupyter、code-server、VNC、串口首次开机"),
            ("设备管理", "系统信息、诊断、外设检查、PyTorch 环境安装"),
            ("应用市场", "YOLO、LLM、RAG、机器人示例，装好即可运行"),
            ("Skills 中心", "Claude / Codex / OpenClaw 技能包推送到 Jetson"),
            ("AI Agent", "在桌面端驱动 Claude / Codex CLI 操作设备"),
            ("OTA 与备份", "向导式 JetPack 升级，NVMe 全盘镜像备份与恢复"),
            ("社区资源", "Wiki、论坛、GitHub、NGC、Hugging Face 一键直达"),
        ],
        "grid": [
            ("00_flash", "烧录中心", "型号与 L4T 匹配、下载、校验、APX 检测、烧录"),
            ("01_remote", "远程开发", "SSH、终端、Jupyter、VS Code、VNC、网络共享"),
            ("02_devices", "设备管理", "诊断、外设检查、PyTorch 环境配置"),
            ("03_apps", "应用市场", "边缘 AI 示例：YOLO、LLM、RAG、机器人"),
            ("04_skills", "Skills 中心", "技能库经 SFTP 部署到设备"),
            ("05_agent", "AI Agent", "桌面端驱动 Claude / Codex / OpenClaw"),
            ("06_ota", "OTA 升级", "向导式四步 JetPack 升级路径"),
            ("07_backup", "备份与恢复", "NVMe 全盘镜像，SHA256 校验"),
            ("08_community", "社区资源", "Wiki、论坛、GitHub、NGC、Hugging Face"),
        ],
        "thumbs": [("03_apps", "应用市场"), ("04_skills", "Skills 中心"), ("06_ota", "OTA 升级")],
    },
}

C = COPY[LANG]
FEATURES = C["features"]
GRID = C["grid"]


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def backdrop(w: int, h: int, glow_center: tuple[int, int], glow_radius: int) -> Image.Image:
    """Vertical gradient + radial green/cyan glow + fine grid + vignette."""
    yy = np.linspace(0, 1, h)[:, None]
    base = np.zeros((h, w, 3), dtype=np.float32)
    for i in range(3):
        base[..., i] = BG_DEEP[i] + (BG[i] - BG_DEEP[i]) * (yy ** 0.85)
    img = Image.fromarray(base.astype(np.uint8), "RGB").convert("RGB")

    # glows
    gy, gx = np.mgrid[0:h, 0:w]
    for cx, cy, radius, color, strength in (
        (glow_center[0], glow_center[1], glow_radius, GREEN, 0.30),
        (w * 0.08, h * 0.95, int(glow_radius * 0.9), CYAN, 0.10),
    ):
        d = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2).astype(np.float32)
        falloff = np.clip(1 - d / radius, 0, 1) ** 2.2 * strength
        layer = np.zeros((h, w, 3), dtype=np.float32)
        for i in range(3):
            layer[..., i] = color[i]
        img = Image.fromarray(
            np.clip(np.asarray(img, dtype=np.float32) * (1 - falloff[..., None]) + layer * falloff[..., None], 0, 255).astype(np.uint8)
        )

    # grid
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = 48
    for x in range(0, w, step):
        gd.line([(x, 0), (x, h)], fill=(255, 255, 255, 5), width=1)
    for y in range(0, h, step):
        gd.line([(0, y), (w, y)], fill=(255, 255, 255, 4), width=1)
    img = Image.alpha_composite(img.convert("RGBA"), grid)

    # vignette
    vig = np.zeros((h, w), dtype=np.float32)
    nx = (gx - w / 2) / (w / 2)
    ny = (gy - h / 2) / (h / 2)
    vig = np.clip((nx ** 2 + ny ** 2) * 0.55, 0, 0.55)
    arr = np.asarray(img, dtype=np.float32)
    arr[..., :3] *= (1 - vig)[..., None]
    return Image.fromarray(arr.astype(np.uint8)).convert("RGB")


def rounded(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.size[0] - 1, img.size[1] - 1], radius, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def drop_shadow(canvas: Image.Image, box: tuple[int, int, int, int], radius: int,
                blur: int = 36, offset=(0, 18), alpha: int = 150) -> None:
    x0, y0, x1, y1 = box
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([x0 + offset[0], y0 + offset[1], x1 + offset[0], y1 + offset[1]],
                        radius, fill=(0, 0, 0, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(layer)


def paste_shot(canvas: Image.Image, path: Path, box: tuple[int, int, int, int],
               radius: int = 16, shadow: bool = True) -> None:
    x0, y0, x1, y1 = box
    shot = Image.open(path).convert("RGB").resize((x1 - x0, y1 - y0), Image.LANCZOS)
    if shadow:
        drop_shadow(canvas, box, radius)
    canvas.alpha_composite(rounded(shot, radius), (x0, y0))
    # 1px top highlight + hairline border, matching the app's card language
    hl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(hl)
    d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius, outline=(255, 255, 255, 34), width=1)
    d.rounded_rectangle([x0 + 1, y0 + 1, x1 - 2, y0 + 6], radius, outline=(255, 255, 255, 26), width=1)
    canvas.alpha_composite(hl)


def draw_feature(d: ImageDraw.ImageDraw, x: int, y: int, title: str, desc: str,
                 title_font: ImageFont.FreeTypeFont, desc_font: ImageFont.FreeTypeFont,
                 max_w: int) -> None:
    # green marker: rounded square + ring
    d.rounded_rectangle([x, y + 6, x + 12, y + 18], 3, fill=GREEN)
    d.ellipse([x - 6, y, x + 18, y + 24], outline=(141, 194, 31, 60), width=1)
    d.text((x + 30, y), title, font=title_font, fill=TEXT)
    d.text((x + 30, y + 34), desc, font=desc_font, fill=TEXT3)
    w = d.textlength(desc, font=desc_font)
    if w > max_w:
        print(f"WARN: description overflows by {int(w - max_w)}px: {desc}")


def banner() -> Path:
    W, H = 2000, 1125
    canvas = backdrop(W, H, (1450, 520), 900).convert("RGBA")
    d = ImageDraw.Draw(canvas)

    f_title = font(F_BOLD, 52)
    f_sub = font(F_REG, 21)
    f_feat = font(F_BOLD, 25)
    f_desc = font(F_REG, 17)
    f_thumb = font(F_MED, 15)

    # header
    icon = Image.open(ICON).convert("RGBA")
    icon = icon.resize((84, 84), Image.LANCZOS)
    canvas.alpha_composite(rounded(icon, 20), (72, 62))
    d.text((180, 63), "Seeed Jetson Develop Tool", font=f_title, fill=TEXT)
    d.text((182, 128), C["subtitle"], font=f_sub, fill=TEXT2)
    # green underline accent
    d.rounded_rectangle([182, 160, 182 + 96, 164], 2, fill=GREEN)

    # feature list
    y = 232
    for title, desc in FEATURES:
        draw_feature(d, 78, y, title, desc, f_feat, f_desc, 700)
        y += 100

    # hero screenshot
    paste_shot(canvas, SHOTS / "00_flash.png", (860, 226, 1868, 856), radius=18)

    # thumbs
    tx = 860
    for name, label in C["thumbs"]:
        paste_shot(canvas, SHOTS / f"{name}.png", (tx, 902, tx + 320, 1102), radius=12, shadow=True)
        d.text((tx + 2, 874), label, font=f_thumb, fill=TEXT2)
        tx += 344

    out = OUT / f"promo_banner_{LANG}_2000x1125.png"
    canvas.convert("RGB").save(out)
    return out


def grid_poster() -> Path:
    W, H = 1800, 1800
    canvas = backdrop(W, H, (900, 300), 1100).convert("RGBA")
    d = ImageDraw.Draw(canvas)

    f_title = font(F_BOLD, 56)
    f_sub = font(F_REG, 24)
    f_cell = font(F_BOLD, 26)
    f_cap = font(F_REG, 17)

    icon = Image.open(ICON).convert("RGBA")
    icon = icon.resize((92, 92), Image.LANCZOS)
    canvas.alpha_composite(rounded(icon, 22), (72, 64))
    d.text((186, 64), "Seeed Jetson Develop Tool", font=f_title, fill=TEXT)
    d.text((188, 132), C["grid_subtitle"],
           font=f_sub, fill=TEXT2)
    d.rounded_rectangle([188, 172, 188 + 110, 176], 2, fill=GREEN)

    cell_w, gap, top = 528, 36, 236
    cell_h, img_h = 452, 300
    for i, (slug, title, cap) in enumerate(GRID):
        r, c = divmod(i, 3)
        x = 72 + c * (cell_w + gap)
        y = top + r * (cell_h + gap)
        # card
        card = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([x, y, x + cell_w, y + cell_h], 18, fill=(25, 35, 51, 255),
                             outline=(255, 255, 255, 20), width=1)
        canvas.alpha_composite(card)
        paste_shot(canvas, SHOTS / f"{slug}.png",
                   (x + 18, y + 18, x + cell_w - 18, y + 18 + img_h), radius=12, shadow=False)
        d.text((x + 20, y + img_h + 34), title, font=f_cell, fill=TEXT)
        d.text((x + 20, y + img_h + 74), cap, font=f_cap, fill=TEXT3)
        w = d.textlength(cap, font=f_cap)
        if w > cell_w - 40:
            print(f"WARN: caption overflow in {slug}: {int(w)}px")

    out = OUT / f"promo_grid_{LANG}_1800x1800.png"
    canvas.convert("RGB").save(out)
    return out


if __name__ == "__main__":
    p1 = banner()
    p2 = grid_poster()
    for p in (p1, p2):
        print(f"{p}  {p.stat().st_size // 1024} KB")
