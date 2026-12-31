"""
Seeed Jetson Develop Tool - 主窗口 V2
无边框大气风格 - 用背景层次代替线条
"""
import json
import logging
import os
import re
import sys
import threading
import traceback
from pathlib import Path

from qtpy.QtCore import Qt, QPoint, QRect, QEvent, QTimer, QtMsgType, qInstallMessageHandler, QPropertyAnimation, QEasingCurve
from qtpy.QtGui import QColor, QPixmap, QPainter, QCursor
from qtpy.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame,
    QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QToolButton, QMenu,
    QTextEdit, QStackedWidget,
)


# 使用新的无边框主题
from .theme import (
    C_BG, C_BG_DEEP, C_CARD, C_CARD_LIGHT,
    C_GREEN, C_BLUE, C_ORANGE,
    C_TEXT, C_TEXT2, C_TEXT3,
    pt, make_label, make_button, make_card,
    apply_shadow, apply_app_theme, build_app_font,
)
from ..core.platform_detect import is_jetson
from ..core.events import bus
from ..resources import resolve_runtime_path
from .ai_chat import FloatingAIAssistant
from .app_icon import apply_app_icon
from .. import __version__
from ..data_update import load_json_data, update_bsp_links_from_github
from .i18n import get_language, set_language as _save_language, t
from .runtime_i18n import apply_language


log = logging.getLogger("seeed")


def _qt_message_handler(msg_type, context, message):
    if msg_type == QtMsgType.QtWarningMsg and "DirectWrite: CreateFontFaceFromHDC() failed" in message:
        return
    sys.stderr.write(message + "\n")
    sys.stderr.flush()


# ─────────────────────────────────────────────
#  颜色常量（兼容旧代码）
# ─────────────────────────────────────────────
C_SIDEBAR   = C_BG_DEEP
C_TOPBAR    = C_BG_DEEP


def shadow(widget, blur=20, y=4, alpha=60):
    """兼容旧代码的阴影函数"""
    return apply_shadow(widget, blur, y, alpha)


def card_frame(radius=12):
    """兼容旧代码的卡片函数"""
    return make_card(radius)


def make_btn(text, primary=False, danger=False, small=False):
    """兼容旧代码的按钮函数"""
    return make_button(text, primary, small, danger)


NAV_ITEMS = [
    ("flash", "main.nav.flash"),
    ("remote", "main.nav.remote"),
    ("devices", "main.nav.devices"),
    ("apps", "main.nav.apps"),
    ("skills", "main.nav.skills"),
    ("agent", "main.nav.agent"),
    ("ota", "main.nav.ota"),
    ("backup", "main.nav.backup"),
    ("community", "main.nav.community"),
]


class SidebarButton(QPushButton):
    """侧边栏按钮 - 带平滑 hover 光晕过渡"""
    def __init__(self, label, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)
        self._label = label
        self.setText(label)
        self.setFixedHeight(pt(44))
        self._hover_glow = 0.0
        self._target_hover = 0.0
        self._hover_timer = QTimer(self)
        self._hover_timer.timeout.connect(self._update_hover)
        self._apply_style(False)

    def _apply_style(self, active):
        fs = pt(13)
        pad = pt(20)
        if active:
            # 选中态：背景高亮 + 滑块承担左边框指示，按钮本身不再画左边框
            self.setStyleSheet(f"""
                QPushButton {{
                    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                        stop:0 rgba(141,194,31,0.18), stop:1 rgba(141,194,31,0.06));
                    border: none;
                    border-radius: 0px;
                    border-top-right-radius: 10px;
                    border-bottom-right-radius: 10px;
                    color: {C_GREEN};
                    font-size: {fs}pt;
                    font-weight: 700;
                    text-align: left;
                    padding-left: {pad}px;
                    margin: 0 8px 0 0;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    border-radius: 10px;
                    color: {C_TEXT2};
                    font-size: {fs}pt;
                    font-weight: 400;
                    text-align: left;
                    padding-left: {pad}px;
                    margin: 0 8px;
                }}
                QPushButton:hover {{
                    background: rgba(255,255,255,0.06);
                    color: {C_TEXT};
                    border-left: 2px solid rgba(141,194,31,0.40);
                    padding-left: {pad - 2}px;
                }}
                QPushButton:pressed {{
                    background: rgba(255,255,255,0.03);
                    color: {C_TEXT2};
                }}
            """)

    def setActive(self, v):
        self._apply_style(v)

    def enterEvent(self, event):
        self._target_hover = 1.0
        if not self._hover_timer.isActive():
            self._hover_timer.start(16)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._target_hover = 0.0
        if not self._hover_timer.isActive():
            self._hover_timer.start(16)
        super().leaveEvent(event)

    def _update_hover(self):
        step = 0.10
        if self._target_hover > self._hover_glow:
            self._hover_glow = min(self._target_hover, self._hover_glow + step)
        elif self._target_hover < self._hover_glow:
            self._hover_glow = max(self._target_hover, self._hover_glow - step)
        else:
            self._hover_timer.stop()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        # 未选中状态下叠加 hover 光晕
        if self._hover_glow > 0.01 and not self.isChecked():
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            from qtpy.QtGui import QLinearGradient
            bar_w = int(3 * self._hover_glow)
            grad = QLinearGradient(0, 0, bar_w, 0)
            grad.setColorAt(0, QColor(141, 194, 31, int(140 * self._hover_glow)))
            grad.setColorAt(1, QColor(141, 194, 31, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawRect(0, 6, bar_w, self.height() - 12)


# ─────────────────────────────────────────────
#  主窗口
# ─────────────────────────────────────────────
class MainWindowV2(QMainWindow):
    def __init__(self):
        super().__init__()
        self.data_path = Path(__file__).parent.parent / "data"
        self.project_root = Path(__file__).resolve().parents[2]
        self._lang = get_language()
        self._drag = False
        self._drag_pos = QPoint()
        self._resize_edge = None   # 当前拖拽的边缘方向
        self._resize_start_pos = None
        self._resize_start_geom = None
        self._resize_cursor_overridden = False
        self._normal_geometry = None
        self._nav_btns = []
        self._current_page = 0
        self._is_jetson = is_jetson()
        self._remote_connected = False
        apply_app_icon(self)

        # BSP data updates are now manual via Flash page "Update Download Source" button.
        # Keep the refresh helper available for future use but do not auto-run on startup.
        # refreshed = update_bsp_links_from_github(timeout=(1, 2))
        # if not refreshed:
        #     self._start_bsp_data_refresh()

        bus.device_connected.connect(self._on_remote_connected)
        bus.device_disconnected.connect(self._on_remote_disconnected)
        bus.navigate_to.connect(self._set_page)

        self.l4t_data = []
        self.product_images = {}
        self.recovery_guides = {}
        self.products = {}
        self._load_data()
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
        self._init_ui()

        # Start periodic device status detection for top-right status dot
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._update_top_status)
        self._status_timer.start(3000)  # check every 3 seconds

    def _load_data(self):
        try:
            self.l4t_data = load_json_data("l4t_data.json", [])
            for item in self.l4t_data:
                p = item["product"]
                self.products.setdefault(p, []).append(item["l4t"])
        except Exception: pass
        try:
            self.product_images = load_json_data("product_images.json", {})
        except Exception: pass
        try:
            self.recovery_guides = load_json_data("recovery_guides.json", {})
        except Exception: pass

    def _start_bsp_data_refresh(self):
        def _refresh():
            update_bsp_links_from_github()

        thread = threading.Thread(target=_refresh, name="bsp-data-refresh", daemon=True)
        thread.start()

    def _init_ui(self):
        self.setWindowTitle(t("main.app_title", lang=self._lang))
        self.setMinimumSize(1120 if self._lang == "en" else 1080, 720)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setMouseTracking(True)   # 不按键也能收到 mouseMoveEvent，用于边缘 cursor 更新

        root = QWidget()
        root.setMouseTracking(True)
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 标题栏
        root_layout.addWidget(self._build_titlebar())

        # 主体：侧边栏 + 内容区
        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        body_layout.addWidget(self._build_sidebar())

        content_area = QWidget()
        content_area.setObjectName("ContentArea")
        content_area.setStyleSheet(f"background:{C_BG};")
        content_area.setMouseTracking(True)
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background:transparent;")
        from seeed_jetson_develop.modules.flash.page import build_page as _flash_page
        from seeed_jetson_develop.modules.ota.page import build_page as _ota_page
        from seeed_jetson_develop.modules.devices.page import build_page as _devices_page
        from seeed_jetson_develop.modules.community.page import build_page as _community_page
        from seeed_jetson_develop.modules.remote.page import build_page as _remote_page
        # 顺序必须与 NAV_ITEMS 一致: flash, remote, devices, apps, skills, agent, ota, backup, community
        self.stack.addWidget(_flash_page())        # 0
        self.stack.addWidget(_remote_page())       # 1
        self.stack.addWidget(_devices_page())      # 2
        # Apps 页面延迟加载（placeholder 占位，首次访问时替换）
        self._apps_placeholder = QWidget()
        self._apps_placeholder.setStyleSheet(f"background:{C_BG};")
        self._apps_built = False
        self.stack.addWidget(self._apps_placeholder)   # 3: apps
        # Skills 页面延迟加载
        self._skills_placeholder = QWidget()
        self._skills_placeholder.setStyleSheet(f"background:{C_BG};")
        self._skills_built = False
        self.stack.addWidget(self._skills_placeholder) # 4: skills
        # Agent 页面延迟加载
        self._agent_placeholder = QWidget()
        self._agent_placeholder.setStyleSheet(f"background:{C_BG};")
        self._agent_built = False
        self.stack.addWidget(self._agent_placeholder)  # 5: agent
        self.stack.addWidget(_ota_page())          # 6
        from seeed_jetson_develop.modules.backup_restore.page import build_page as _backup_page
        self.stack.addWidget(_backup_page())        # 7: backup & restore
        self.stack.addWidget(_community_page(self.products, self.product_images))  # 8: community
        content_layout.addWidget(self.stack)

        body_layout.addWidget(content_area, 1)
        root_layout.addWidget(body, 1)
        self._content_area = content_area

        # 内容区背景装饰动画层（不在 layout 中，安全）
        from .widgets.content_bg_anim import ContentBackground
        self._content_bg = ContentBackground(content_area)
        self._content_bg.lower()

        # 页面切换扫描线过场（在 stack 上方，不在 layout 中）
        from .widgets.scan_line_overlay import ScanLineOverlay
        self._scan_overlay = ScanLineOverlay(content_area)
        self._scan_overlay.set_target(self.stack)
        self._scan_overlay.hide()
        self._sync_content_overlays()
        content_area.installEventFilter(self)
        self.stack.installEventFilter(self)

        self._set_page(0)
        self._floating_ai = FloatingAIAssistant(self, nav_index=5)
        self._apply_runtime_language()

    def _sync_content_overlays(self):
        """Keep decorative overlays matched to the live content/stack geometry."""
        area = getattr(self, "_content_area", None)
        if area is None:
            return
        if hasattr(self, "_content_bg") and self._content_bg is not None:
            self._content_bg.setGeometry(0, 0, max(0, area.width()), max(0, area.height()))
            self._content_bg.lower()
        if hasattr(self, "_scan_overlay") and self._scan_overlay is not None:
            geo = self.stack.geometry()
            if geo.width() <= 0 or geo.height() <= 0:
                geo = QRect(0, 0, area.width(), area.height())
            self._scan_overlay.setGeometry(geo)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_content_overlays()

    # ── 标题栏 - 带底部微光分隔线 ───────────────────────
    def _build_titlebar(self):
        bar = QFrame()
        bar.setFixedHeight(pt(64))
        bar.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #0E1620, stop:1 {C_BG_DEEP});
                border: none;
            }}
        """)
        bar.installEventFilter(self)

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 0, 12, 0)
        lay.setSpacing(12)

        # Logo — 呼吸发光动画版
        from .widgets.breathing_logo import BreathingLogo
        logo_widget = BreathingLogo(bar)
        lay.addWidget(logo_widget)

        # 分隔点
        dot = QLabel("·")
        dot.setStyleSheet(f"color:{C_TEXT3}; font-size:20px; background:transparent;")
        lay.addWidget(dot)

        self._title_label = QLabel(t("main.title.tool", lang=self._lang))
        self._title_label.setStyleSheet(f"color:{C_TEXT2}; font-size:{pt(13)}pt; background:transparent; font-weight:500;")
        lay.addWidget(self._title_label)
        lay.addStretch()

        # 状态指示
        self.status_dot = QLabel(t("common.ready", lang=self._lang))
        self.status_dot.setStyleSheet(f"""
            color: {C_GREEN};
            font-size: {pt(11)}pt;
            background: transparent;
            padding: 0;
        """)
        lay.addWidget(self.status_dot)

        self.lang_menu_btn = QToolButton()
        self.lang_menu_btn.setCursor(Qt.PointingHandCursor)
        self.lang_menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.lang_menu_btn.setFixedSize(pt(124), pt(34))
        self.lang_menu_btn.setStyleSheet(f"""
            QToolButton {{
                background: rgba(255,255,255,0.06);
                border: 1px solid rgba(255,255,255,0.10);
                border-radius: 8px;
                color: {C_TEXT2};
                font-size: {pt(10)}pt;
                font-weight: 600;
                padding: 0 24px 0 12px;
                text-align: left;
            }}
            QToolButton:hover {{
                background: rgba(255,255,255,0.10);
                color: {C_TEXT};
            }}
            QToolButton::menu-indicator {{
                subcontrol-origin: padding;
                subcontrol-position: center right;
                right: 10px;
                image: none;
                width: 0;
                height: 0;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid {C_TEXT2};
            }}
        """)

        self.lang_menu = QMenu(self.lang_menu_btn)
        self.lang_menu.setStyleSheet(f"""
            QMenu {{
                background: {C_CARD};
                color: {C_TEXT};
                border: 1px solid rgba(255,255,255,0.08);
                padding: 6px 0;
            }}
            QMenu::item {{
                padding: 8px 18px;
                background: transparent;
            }}
            QMenu::item:selected {{
                background: rgba(122,179,23,0.18);
            }}
        """)
        self._lang_actions = {}
        for code, text in [("en", "English"), ("zh-CN", "中文")]:
            action = self.lang_menu.addAction(text)
            action.setCheckable(True)
            action.triggered.connect(lambda checked=False, lang=code: self._set_language(lang))
            self._lang_actions[code] = action
        self.lang_menu_btn.setMenu(self.lang_menu)
        lay.addWidget(self.lang_menu_btn)

        lay.addSpacing(16)

        # 窗口控制按钮
        for sym, slot, hover_col in [
            ("−", self.showMinimized, C_TEXT2),
            ("□", self._toggle_max,   C_TEXT2),
            ("×", self.close,         "#FF6B6B"),
        ]:
            b = QPushButton(sym)
            b.setFixedSize(pt(36), pt(32))
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    color: {C_TEXT3};
                    font-size: {pt(14)}pt;
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    background: rgba(255,255,255,0.08);
                    color: {hover_col};
                }}
            """)
            b.clicked.connect(slot)
            lay.addWidget(b)

        self._titlebar = bar
        return bar

    def _toggle_max(self):
        if self.isMaximized():
            self.showNormal()
            if self._normal_geometry:
                self.setGeometry(self._normal_geometry)
            return
        self._normal_geometry = self.geometry()
        self.showMaximized()

    def _restore_from_maximized_for_drag(self, global_pos):
        if not self.isMaximized():
            return
        geo = self._normal_geometry or QRect(0, 0, max(self.minimumWidth(), 1280), max(self.minimumHeight(), 800))
        width = max(self.minimumWidth(), geo.width())
        height = max(self.minimumHeight(), geo.height())
        screen = QApplication.screenAt(global_pos)
        available = screen.availableGeometry() if screen else QApplication.primaryScreen().availableGeometry()
        frame = self.frameGeometry()
        x_ratio = max(0.15, min(0.85, (global_pos.x() - frame.x()) / max(1, frame.width())))
        x = global_pos.x() - int(width * x_ratio)
        y = available.y()
        x = max(available.x(), min(x, available.right() - width + 1))
        self.showNormal()
        self.setGeometry(x, y, width, height)
        self._drag_pos = global_pos - self.frameGeometry().topLeft()

    def _get_resize_edge(self, pos):
        """Detect window-edge / corner hit zone for frameless resize.

        Corners use a larger square so diagonal resize is easy to grab even
        when child widgets cover the client area.
        """
        if self.isMaximized():
            return None
        edge = 8
        corner = 18
        x, y = pos.x(), pos.y()
        w, h = self.width(), self.height()
        if w < 2 * corner or h < 2 * corner:
            return None

        near_l = x <= corner
        near_r = x >= w - corner
        near_t = y <= corner
        near_b = y >= h - corner

        # Prefer corners (diagonal) over single-axis edges.
        if near_t and near_l:
            return "tl"
        if near_t and near_r:
            return "tr"
        if near_b and near_l:
            return "bl"
        if near_b and near_r:
            return "br"
        if x <= edge:
            return "l"
        if x >= w - edge:
            return "r"
        if y <= edge:
            return "t"
        if y >= h - edge:
            return "b"
        return None

    _EDGE_CURSORS = {
        "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor,
        "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
        "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor,
        "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
    }

    def _window_pos_from_event(self, ev):
        """Map a mouse event to main-window coordinates."""
        try:
            gp = ev.globalPosition().toPoint()
        except AttributeError:
            gp = ev.globalPos()
        return self.mapFromGlobal(gp), gp

    def _apply_resize_delta(self, global_pos):
        delta = global_pos - self._resize_start_pos
        g = self._resize_start_geom
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        dx, dy = delta.x(), delta.y()
        min_w, min_h = self.minimumWidth(), self.minimumHeight()
        edge = self._resize_edge
        if "r" in edge:
            w = max(min_w, w + dx)
        if "b" in edge:
            h = max(min_h, h + dy)
        if "l" in edge:
            new_w = max(min_w, w - dx)
            x = x + (w - new_w)
            w = new_w
        if "t" in edge:
            new_h = max(min_h, h - dy)
            y = y + (h - new_h)
            h = new_h
        self.setGeometry(x, y, w, h)

    def _set_resize_cursor(self, edge):
        cursor = self._EDGE_CURSORS.get(edge)
        if cursor is None:
            if self._resize_cursor_overridden:
                QApplication.restoreOverrideCursor()
                self._resize_cursor_overridden = False
            return
        if self._resize_cursor_overridden:
            QApplication.changeOverrideCursor(cursor)
        else:
            QApplication.setOverrideCursor(cursor)
            self._resize_cursor_overridden = True

    def _clear_resize_cursor(self):
        if getattr(self, "_resize_cursor_overridden", False):
            QApplication.restoreOverrideCursor()
            self._resize_cursor_overridden = False

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            edge = self._get_resize_edge(ev.pos())
            if edge:
                self._resize_edge = edge
                try:
                    self._resize_start_pos = ev.globalPosition().toPoint()
                except AttributeError:
                    self._resize_start_pos = ev.globalPos()
                self._resize_start_geom = self.geometry()
                self._set_resize_cursor(edge)
                ev.accept()
                return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._resize_edge and self._resize_start_pos:
            try:
                gp = ev.globalPosition().toPoint()
            except AttributeError:
                gp = ev.globalPos()
            self._apply_resize_delta(gp)
            ev.accept()
            return
        edge = self._get_resize_edge(ev.pos())
        if edge:
            self._set_resize_cursor(edge)
        else:
            self._clear_resize_cursor()
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        self._resize_edge = None
        self._resize_start_pos = None
        self._resize_start_geom = None
        self._clear_resize_cursor()
        super().mouseReleaseEvent(ev)

    def eventFilter(self, src, ev):
        if self._lang == "en" and ev.type() == QEvent.Show and src is self:
            QTimer.singleShot(0, self._apply_runtime_language)

        # Keep overlays sized when content area / stack layout changes.
        if src in (getattr(self, "_content_area", None), getattr(self, "stack", None)):
            if ev.type() in (QEvent.Resize, QEvent.Show, QEvent.LayoutRequest):
                QTimer.singleShot(0, self._sync_content_overlays)

        # App-wide frameless resize: child widgets otherwise swallow BR corner.
        et = ev.type()
        if et in (QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            if isinstance(src, QWidget) and (src is self or self.isAncestorOf(src)):
                # Never steal events from the floating AI ball / panel.
                ai = getattr(self, "_floating_ai", None)
                if ai is not None:
                    ball = getattr(ai, "_ball", None)
                    panel = getattr(ai, "_panel", None)
                    if src is ball or src is panel or getattr(ai, "_dragging", False):
                        return super().eventFilter(src, ev)
                local, gp = self._window_pos_from_event(ev)
                if et == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                    edge = self._get_resize_edge(local)
                    if edge:
                        self._resize_edge = edge
                        self._resize_start_pos = gp
                        self._resize_start_geom = self.geometry()
                        self._set_resize_cursor(edge)
                        return True
                elif et == QEvent.MouseMove and self._resize_edge and self._resize_start_pos:
                    self._apply_resize_delta(gp)
                    return True
                elif et == QEvent.MouseMove and not self._resize_edge:
                    edge = self._get_resize_edge(local)
                    if edge:
                        self._set_resize_cursor(edge)
                    else:
                        self._clear_resize_cursor()
                elif et == QEvent.MouseButtonRelease and self._resize_edge:
                    self._resize_edge = None
                    self._resize_start_pos = None
                    self._resize_start_geom = None
                    self._clear_resize_cursor()
                    return True

        if src is getattr(self, "_titlebar", None):
            if ev.type() == QEvent.MouseButtonDblClick:
                self._toggle_max(); return True
            if ev.type() == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                # Don't start window-drag when grabbing the top resize edge.
                local, _gp = self._window_pos_from_event(ev)
                if self._get_resize_edge(local):
                    return False
                self._drag = True
                if not self.isMaximized():
                    self._normal_geometry = self.geometry()
                try:
                    self._drag_pos = ev.globalPosition().toPoint() - self.frameGeometry().topLeft()
                except AttributeError:
                    self._drag_pos = ev.globalPos() - self.frameGeometry().topLeft()
                return True
            if ev.type() == QEvent.MouseMove and self._drag:
                if self.isMaximized():
                    self._restore_from_maximized_for_drag(ev.globalPos() if hasattr(ev, "globalPos") else ev.globalPosition().toPoint())
                try:
                    gp = ev.globalPosition().toPoint()
                except AttributeError:
                    gp = ev.globalPos()
                self.move(gp - self._drag_pos); return True
            if ev.type() == QEvent.MouseButtonRelease:
                self._drag = False; return True
        return super().eventFilter(src, ev)

    # ── 侧边栏 - 带右侧微光分隔线 ──────────────────────
    def _build_sidebar(self):
        sidebar = QWidget()
        sidebar.setFixedWidth(pt(220) if self._lang == "en" else pt(200))
        sidebar.setStyleSheet(f"""
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 {C_BG_DEEP}, stop:1 #0D1520);
            border-right: 1px solid rgba(255,255,255,0.05);
        """)
        self._sidebar = sidebar

        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        # 品牌区 - 与标题栏同色，无下边框
        brand_container = QWidget()
        brand_container.setFixedHeight(pt(64))
        brand_container.setStyleSheet(f"background: {C_BG_DEEP};")
        brand_lay = QVBoxLayout(brand_container)
        brand_lay.setContentsMargins(pt(20), 0, 0, 0)
        brand_lay.setSpacing(4)
        brand_lay.setAlignment(Qt.AlignVCenter)
        brand_lay.addWidget(make_label("Seeed Studio", 10, C_TEXT3))
        self._brand_label = make_label(t("main.brand.workspace", lang=self._lang), 12, C_TEXT2, bold=True)
        brand_lay.addWidget(self._brand_label)
        lay.addWidget(brand_container)

        lay.addSpacing(0)

        # 导航按钮
        for idx, (key, label_key) in enumerate(NAV_ITEMS):
            btn = SidebarButton(t(label_key, lang=self._lang))
            btn._i18n_key = label_key
            btn.clicked.connect(lambda _, i=idx: self._set_page(i))
            lay.addWidget(btn)
            self._nav_btns.append(btn)

        # 导航滑块指示器（绿色竖条，随选中项滑动）
        self._nav_slider = QFrame(sidebar)
        self._nav_slider.setFixedWidth(pt(3))
        self._nav_slider.setStyleSheet(f"""
            QFrame {{
                background: {C_GREEN};
                border-radius: {pt(2)}px;
            }}
        """)
        self._nav_slider.hide()

        lay.addStretch()

        # 后台运行中的任务面板（torch 安装、app 安装等最小化后显示在此）
        from .widgets.running_tasks import RunningTaskPanel
        self._running_task_panel = RunningTaskPanel()
        lay.addWidget(self._running_task_panel)

        # 底部状态 - 呼吸指示灯 + 文字
        status_container = QWidget()
        status_container.setStyleSheet("background:transparent;")
        status_lay = QHBoxLayout(status_container)
        status_lay.setContentsMargins(pt(20), 8, 0, 4)
        status_lay.setSpacing(6)
        status_lay.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        from .widgets.breathing_dot import BreathingDot
        self._env_dot = BreathingDot(color=C_GREEN, size=8)
        self._env_dot.start()
        self._env_text = QLabel(t("common.status.no_device", lang=self._lang))
        self._env_text.setStyleSheet(f"color:{C_ORANGE}; font-size:{pt(10)}pt; background:transparent;")
        status_lay.addWidget(self._env_dot)
        status_lay.addWidget(self._env_text)
        lay.addWidget(status_container)

        # 首次引导入口
        self._guide_btn = make_button("?  " + t("onboarding.guide_menu", lang=self._lang))
        guide_btn = self._guide_btn
        guide_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(141,194,31,0.08);
                border: 1px solid rgba(141,194,31,0.25);
                color: {C_GREEN};
                font-size: {pt(10)}px;
                font-weight: 600;
                text-align: center;
                padding: 6px 0;
                border-radius: 6px;
                margin: 0 {pt(16)}px;
            }}
            QPushButton:hover {{
                background: rgba(141,194,31,0.18);
                border-color: rgba(141,194,31,0.45);
                color: {C_GREEN};
            }}
            QPushButton:pressed {{
                background: rgba(141,194,31,0.25);
                border-color: rgba(141,194,31,0.55);
            }}
        """)
        guide_btn.clicked.connect(self._show_onboarding)
        lay.addWidget(guide_btn)

        ver = make_label(f"v{__version__}", 9, C_TEXT3)
        ver.setContentsMargins(pt(20), 0, 0, pt(12))
        lay.addWidget(ver)

        self._update_env_label()
        return sidebar

    def _animate_nav_slider(self, idx):
        """导航滑块平滑滑动到目标按钮位置。
        
        _nav_slider 不在任何 layout 中，QPropertyAnimation 操作其 geometry 是安全的。
        """
        if not hasattr(self, '_nav_slider') or not self._nav_btns:
            return
        btn = self._nav_btns[idx]
        if not btn.isVisible():
            return
        
        # 获取按钮在 sidebar 中的坐标
        pos = btn.mapTo(self._sidebar, QPoint(0, 0))
        target_y = pos.y() + 4
        target_h = btn.height() - 8
        target_geo = QRect(0, target_y, pt(3), target_h)
        
        if not self._nav_slider.isVisible():
            self._nav_slider.setGeometry(target_geo)
            self._nav_slider.show()
            return
        
        # 销毁旧动画（如果存在）
        old_anim = getattr(self._nav_slider, '_anim', None)
        if old_anim is not None:
            old_anim.stop()
            old_anim.deleteLater()
        
        anim = QPropertyAnimation(self._nav_slider, b"geometry")
        anim.setDuration(280)
        anim.setStartValue(self._nav_slider.geometry())
        anim.setEndValue(target_geo)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._nav_slider._anim = anim

    def _set_page(self, idx):
        if idx == getattr(self, '_current_page', -1):
            return

        # 导航滑块动画
        self._animate_nav_slider(idx)

        # Apps 页面（index=3）首次访问时懒加载
        if idx == 3 and not self._apps_built:
            try:
                from seeed_jetson_develop.modules.apps.page import build_page as _apps_page
                real_page = _apps_page()
            except Exception:
                msg = traceback.format_exc()
                log.error("failed to build App Market page\n%s", msg)
                real_page = self._build_lazy_error_page(
                    t("main.lazy.apps_error_title", lang=self._lang),
                    t("main.lazy.load_error_message", lang=self._lang),
                    msg,
                )
            self._apps_built = True
            _apps_idx = self.stack.indexOf(self._apps_placeholder)
            self.stack.removeWidget(self._apps_placeholder)
            self.stack.insertWidget(_apps_idx, real_page)
            self._apps_placeholder.deleteLater()
            if self._lang == "en":
                from .runtime_i18n import apply_language
                apply_language(real_page, "en")
        # Skills 页面（index=4）首次访问时懒加载
        if idx == 4 and not self._skills_built:
            try:
                from seeed_jetson_develop.modules.skills.page import build_page as _skills_page
                real_page = _skills_page()
            except Exception:
                msg = traceback.format_exc()
                log.error("failed to build Skills page\n%s", msg)
                real_page = self._build_lazy_error_page(
                    t("main.lazy.skills_error_title", lang=self._lang),
                    t("main.lazy.load_error_message", lang=self._lang),
                    msg,
                )
            self._skills_built = True
            _skills_idx = self.stack.indexOf(self._skills_placeholder)
            self.stack.removeWidget(self._skills_placeholder)
            self.stack.insertWidget(_skills_idx, real_page)
            self._skills_placeholder.deleteLater()
            if self._lang == "en":
                from .runtime_i18n import apply_language
                apply_language(real_page, "en")
        # Agent 页面（index=5）首次访问时懒加载
        if idx == 5 and not self._agent_built:
            try:
                from seeed_jetson_develop.modules.agent import build_page as _agent_page
                real_page = _agent_page()
            except Exception:
                msg = traceback.format_exc()
                log.error("failed to build Agent page\n%s", msg)
                real_page = self._build_lazy_error_page(
                    t("main.nav.agent", lang=self._lang),
                    t("main.lazy.load_error_message", lang=self._lang),
                    msg,
                )
            self._agent_built = True
            _agent_idx = self.stack.indexOf(self._agent_placeholder)
            self.stack.removeWidget(self._agent_placeholder)
            self.stack.insertWidget(_agent_idx, real_page)
            self._agent_placeholder.deleteLater()
        self._current_page = idx
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._nav_btns):
            btn.setActive(i == idx)

    def _build_lazy_error_page(self, title: str, message: str, detail: str) -> QWidget:
        page = QWidget()
        page.setStyleSheet(f"background:{C_BG};")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(pt(32), pt(28), pt(32), pt(28))
        lay.setSpacing(pt(18))

        card = make_card(12)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(pt(24), pt(20), pt(24), pt(20))
        card_lay.setSpacing(pt(12))
        card_lay.addWidget(make_label(title, 16, C_TEXT, bold=True))
        card_lay.addWidget(make_label(message, 12, C_TEXT2, wrap=True))

        detail_box = QTextEdit()
        detail_box.setReadOnly(True)
        detail_box.setMinimumHeight(pt(220))
        detail_box.setPlainText(detail[-1500:])
        card_lay.addWidget(detail_box)

        lay.addWidget(card)
        lay.addStretch()
        return page

    def _update_env_label(self):
        if not hasattr(self, "_env_dot"):
            return
        # 宣传片模拟: SIM_DEVICE_LABEL=recovery|ssh 时伪造设备状态
        sim = os.environ.get("SIM_DEVICE_LABEL", "").strip().lower()
        if sim == "recovery":
            self._env_text.setText(t("common.status.recovery", lang=self._lang))
            self._env_text.setStyleSheet(f"color:{C_GREEN}; font-size:{pt(10)}pt; background:transparent;")
            self._env_dot.setColor(C_GREEN)
            return
        if sim == "ssh":
            self._env_text.setText(t("common.status.ssh", lang=self._lang))
            self._env_text.setStyleSheet(f"color:{C_BLUE}; font-size:{pt(10)}pt; background:transparent;")
            self._env_dot.setColor(C_BLUE)
            return
        if self._is_jetson:
            self._env_text.setText(t("common.status.local_jetson", lang=self._lang))
            self._env_text.setStyleSheet(f"color:{C_GREEN}; font-size:{pt(10)}pt; background:transparent;")
            self._env_dot.setColor(C_GREEN)
        elif self._remote_connected:
            self._env_text.setText(t("common.status.remote_connected", lang=self._lang))
            self._env_text.setStyleSheet(f"color:{C_BLUE}; font-size:{pt(10)}pt; background:transparent;")
            self._env_dot.setColor(C_BLUE)
        else:
            self._env_text.setText(t("common.status.no_device", lang=self._lang))
            self._env_text.setStyleSheet(f"color:{C_ORANGE}; font-size:{pt(10)}pt; background:transparent;")
            self._env_dot.setColor(C_ORANGE)

    def _on_remote_connected(self, payload: dict):
        self._remote_connected = True
        self._update_env_label()

    def _on_remote_disconnected(self, ip: str):
        self._remote_connected = False
        self._update_env_label()

    # ── 顶部状态栏 — 设备连接状态检测 ───────────
    def _detect_device_status(self) -> tuple[str, str]:
        """Detect Jetson device status and return (status_key, color).

        Priority: Recovery > SSH > Serial > Idle
        Returns status i18n key and color constant.
        """
        # 1. Recovery mode check
        try:
            from seeed_jetson_develop.flash import find_recovery_device_line
            if find_recovery_device_line():
                return ("common.status.recovery", C_GREEN)
        except Exception:
            pass

        # 2. SSH connection check
        if self._remote_connected:
            return ("common.status.ssh", C_BLUE)
        # Also try to ping known remote device if configured
        try:
            from seeed_jetson_develop.modules.remote.connector import check_ssh
            from seeed_jetson_develop.core.config import load_config
            cfg = load_config()
            remote_ip = cfg.get("remote_ip", "")
            if remote_ip and check_ssh(remote_ip, timeout=1):
                return ("common.status.ssh", C_BLUE)
        except Exception:
            pass

        # 3. Serial connection check
        try:
            import glob
            serial_ports = glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")
            if serial_ports:
                return ("common.status.serial", C_ORANGE)
        except Exception:
            pass

        # 4. Idle / no device
        return ("common.ready", C_TEXT3)

    def _update_top_status(self):
        """Update the top-right status_dot label with current device state."""
        if not hasattr(self, "status_dot"):
            return
        key, color = self._detect_device_status()
        text = t(key, lang=self._lang)
        self.status_dot.setText(text)
        self.status_dot.setStyleSheet(f"""
            color: {color};
            font-size: {pt(11)}pt;
            background: transparent;
            padding: 0;
        """)

    # ── 通用页面头部 - 无边框无accent bar ───────
    def _page_header(self, title, subtitle, badge=None):
        header = QWidget()
        header.setFixedHeight(pt(64))
        header.setStyleSheet(f"background: {C_BG_DEEP};")

        lay = QHBoxLayout(header)
        lay.setContentsMargins(pt(32), pt(10), pt(32), pt(10))
        lay.setSpacing(0)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)
        
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(f"color:{C_TEXT}; font-size:{pt(18)}px; font-weight:700; background:transparent;")
        text_col.addWidget(title_lbl)

        sub_lbl = QLabel(subtitle)
        sub_lbl.setStyleSheet(f"color:{C_TEXT3}; font-size:{pt(12)}px; background:transparent;")
        text_col.addWidget(sub_lbl)
        
        lay.addLayout(text_col)
        lay.addStretch()

        if badge:
            b = QLabel(badge)
            b.setStyleSheet(f"""
                background: {C_GREEN};
                color: #071200;
                border-radius: 6px;
                padding: 4px 12px;
                font-size: {pt(10)}pt;
                font-weight: 700;
            """)
            lay.addWidget(b)

        return header

    def _sync_language_selector(self):
        if not hasattr(self, "lang_menu_btn"):
            return
        self.lang_menu_btn.setText(t("common.language", lang=self._lang))
        self.lang_menu_btn.setToolTip(t("common.switch_language", lang=self._lang))
        for code, action in getattr(self, "_lang_actions", {}).items():
            action.setChecked(code == self._lang)

    def _set_language(self, lang: str):
        if not lang or lang == self._lang:
            return
        self._lang = _save_language(lang)
        self._apply_runtime_language()

    def _apply_runtime_language(self):
        apply_language(self, self._lang)
        self.setMinimumSize(1120 if self._lang == "en" else 1080, 720)
        if hasattr(self, "_sidebar"):
            self._sidebar.setFixedWidth(pt(220) if self._lang == "en" else pt(200))
        if hasattr(self, "status_dot"):
            self._update_top_status()
        if hasattr(self, "_title_label"):
            self._title_label.setText(t("main.title.tool", lang=self._lang))
        if hasattr(self, "_brand_label"):
            self._brand_label.setText(t("main.brand.workspace", lang=self._lang))
        if hasattr(self, "_guide_btn"):
            self._guide_btn.setText("?  " + t("onboarding.guide_menu", lang=self._lang))
        self.setWindowTitle(t("main.app_title", lang=self._lang))
        for btn in getattr(self, "_nav_btns", []):
            key = getattr(btn, "_i18n_key", None)
            if key:
                btn.setText(t(key, lang=self._lang))
        if hasattr(self, "stack"):
            for idx in range(self.stack.count()):
                page = self.stack.widget(idx)
                if hasattr(page, "retranslate_ui"):
                    # Backward-compatible: support both retranslate_ui(lang)
                    # and legacy retranslate_ui() page implementations.
                    try:
                        page.retranslate_ui(self._lang)
                    except TypeError:
                        page.retranslate_ui()
                else:
                    apply_language(page, self._lang)
        self._update_env_label()
        self._sync_language_selector()
        # Notify floating AI assistant (ball tooltip)
        if hasattr(self, "_floating_ai") and hasattr(self._floating_ai, "retranslate_ui"):
            self._floating_ai.retranslate_ui(self._lang)

    def _open_url(self, url):
        from qtpy.QtGui import QDesktopServices
        from qtpy.QtCore import QUrl
        QDesktopServices.openUrl(QUrl(url))

    def _show_onboarding(self):
        """手动打开首次启动引导"""
        from seeed_jetson_develop.gui.widgets.onboarding_guide import show_onboarding
        from seeed_jetson_develop.core.config import reset_onboarding
        reset_onboarding()
        show_onboarding(parent=self, lang=self._lang)


# ─────────────────────────────────────────────
#  入口
# ─────────────────────────────────────────────
def main():
    from qtpy.QtGui import QFont, QFontDatabase
    qInstallMessageHandler(_qt_message_handler)
    app = QApplication(sys.argv)
    app.setApplicationName("Seeed Jetson Develop Tool")
    # 全局字体抗锯齿
    font = app.font()
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)
    apply_app_icon()
    
    # 应用全局主题
    apply_app_theme()

    # DPI 自适应字体
    screen = app.primaryScreen()
    if screen:
        dpi = screen.logicalDotsPerInch()
        base_pt = max(11, round(13 * dpi / 96))
        app.setFont(build_app_font(base_pt))

    win = MainWindowV2()

    # 窗口大小基于屏幕可用区域
    if screen:
        geo = screen.availableGeometry()
        min_w, min_h = win.minimumWidth(), win.minimumHeight()
        w = min(max(min_w, 1360), max(min_w, int(geo.width() * 0.78)))
        h = min(max(min_h, 860), max(min_h, int(geo.height() * 0.80)))
        win.resize(w, h)
        # 居中
        win.move(
            geo.x() + (geo.width()  - w) // 2,
            geo.y() + (geo.height() - h) // 2,
        )
        win._normal_geometry = win.geometry()

    win.show()

    # 首次启动引导（延迟弹出，等窗口完全渲染）
    from seeed_jetson_develop.core.config import is_onboarding_dismissed
    if not is_onboarding_dismissed():
        from qtpy.QtCore import QTimer
        def _show_guide():
            from seeed_jetson_develop.gui.widgets.onboarding_guide import show_onboarding
            show_onboarding(parent=win, lang=win._lang if hasattr(win, '_lang') else "zh-CN")
        QTimer.singleShot(800, _show_guide)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
