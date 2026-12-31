"""ThemedMessageBox 回归测试 — 内容必须完整显示, 不允许高度裁剪。

历史 bug: _reposition() 曾把过高的对话框 resize 压短, 正文 (QLabel) 超出
部分被直接裁掉, 长错误/路径提示显示不全。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qtpy.QtWidgets import QApplication, QMessageBox

from seeed_jetson_develop.gui.theme import create_themed_message_box


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv)
    yield inst


def _layout(msg):
    """显示并完成一次布局 (不重复调用 _reposition, 供后续几何断言)。"""
    msg.show()
    msg._reposition()
    QApplication.processEvents()


def _needed_height(label) -> int:
    """QLabel 在**当前宽度**下容纳全部文本所需的高度。

    word-wrap 的 QLabel 在分配高度不足时会绘制全部行后 clip, 所以高度不足
    (而非位置) 才是真裁剪。注意 sizeHint() 不能用: 它按「自然宽度」估算,
    窗口被压窄换行后必然偏大, 会把正常布局误判成裁剪。heightForWidth() 才
    是按实际宽度算出的真实需求。
    """
    return max(label.heightForWidth(label.width()), label.minimumSizeHint().height())


def _geometry_ok(msg) -> tuple[bool, bool, dict]:
    """返回 (文本完整?, 按钮完整?, 几何详情)。"""
    label = msg._text_label
    needed = _needed_height(label)
    text_ok = label.height() >= needed - 1
    footer = msg._button_layout.parentWidget()
    btn_bottom = footer.mapTo(msg, footer.rect().bottomLeft()).y()
    btn_ok = btn_bottom <= msg.height()
    geom = {
        "w": msg.width(),
        "h": msg.height(),
        "label_h": label.height(),
        "label_need": needed,
        "btn_bottom": btn_bottom,
    }
    return (text_ok, btn_ok, geom)


def test_long_text_is_fully_visible(app):
    """长正文必须完整显示, 对话框高度随内容增长而非裁剪 (回归: _reposition 曾 resize 截断)。"""
    # 80 行 ≈ 1600px 高, 必超过旧实现的裁剪阈值 (offscreen 屏 800x800 → 85% = 680px),
    # 只有"高度不裁剪"的实现才能完整显示。
    long_text = "\n".join(
        f"第{i}行 错误详情内容,用于验证 ThemedMessageBox 正文在超长时仍完整显示。"
        for i in range(80)
    )
    msg = create_themed_message_box(
        None, "长标题", long_text,
        icon=QMessageBox.Critical,
        buttons=QMessageBox.Ok,
    )
    _layout(msg)
    text_ok, btn_ok, geom = _geometry_ok(msg)
    msg.close()
    # 回归守卫: 超长文本对话框必须长到能容纳全部 80 行 (旧实现会压回 ~680px 并裁剪)
    assert geom["h"] > 1000, f"对话框高度异常: {geom}"
    assert text_ok, f"长文本被裁剪: {geom}"
    assert btn_ok, f"按钮超出对话框: {geom}"


def test_normal_text_layout(app):
    """常规短文本: 文本与按钮均完整在框内。"""
    msg = create_themed_message_box(
        None, "提示", "操作已完成。",
        icon=QMessageBox.Information,
        buttons=QMessageBox.Ok,
    )
    _layout(msg)
    text_ok, btn_ok, geom = _geometry_ok(msg)
    msg.close()
    assert text_ok, f"文本被裁剪: {geom}"
    assert btn_ok, f"按钮超出对话框: {geom}"


def test_question_with_informative_text(app):
    """带 informative 详情的弹窗: 详情框也需完整显示 (回归: 详情曾被高度压缩)。"""
    msg = create_themed_message_box(
        None, "确认还原", "将覆盖目标盘, 且不可恢复。",
        icon=QMessageBox.Question,
        informative_text="设备必须处于 Recovery (APX) 模式。还原完成前请勿断开 USB, "
        "否则设备可能无法启动。该操作会删除设备上的全部现有数据。",
        buttons=QMessageBox.Yes | QMessageBox.No,
    )
    _layout(msg)
    text_ok, btn_ok, geom = _geometry_ok(msg)
    # informative 标签也需分配高度足够容纳内容
    info_ok = msg._info_label.height() >= _needed_height(msg._info_label) - 1
    msg.close()
    assert text_ok, f"文本被裁剪: {geom}"
    assert btn_ok, f"按钮超出对话框: {geom}"
    assert info_ok, f"informative 详情被裁剪: {geom}"


def test_width_clamp_does_not_lose_text(app):
    """宽度被压到 90% 屏幕宽后换行重排, 仍须完整显示 (回归: resize 后未重新布局)。"""
    text = " ".join(f"内容片段{i}" for i in range(80))
    msg = create_themed_message_box(
        None, "超宽文本", text,
        icon=QMessageBox.Warning,
        buttons=QMessageBox.Ok,
    )
    _layout(msg)
    text_ok, btn_ok, geom = _geometry_ok(msg)
    msg.close()
    assert text_ok, f"压宽后文本被裁剪: {geom}"
    assert btn_ok, f"压宽后按钮超出: {geom}"

def test_detects_truncated_label(app):
    """断言有效性证明: label 高度不足时 _geometry_ok 必须报 False。

    _layout() 已完成布局, 随后人为压矮 label (模拟裁剪故障),
    断言必须能识别 — 防止"改坏但测试全绿"。
    """
    long_text = "\n".join(f"第{i}行内容" for i in range(30))
    msg = create_themed_message_box(
        None, "T", long_text,
        icon=QMessageBox.Warning,
        buttons=QMessageBox.Ok,
    )
    _layout(msg)
    need = _needed_height(msg._text_label)
    msg._text_label.resize(msg._text_label.width(), need // 2)
    msg._text_label.setFixedHeight(need // 2)
    QApplication.processEvents()
    ok, _, geom = _geometry_ok(msg)
    msg.close()
    assert not ok, f"断言未抓住 label 高度不足: {geom}"
