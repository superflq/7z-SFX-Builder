"""内联 SVG 图标集（调用方单色覆盖）。

设计原则：
- 图标本体仍带语义默认色（文件夹=琥珀、保存=蓝、删除=红……），但界面装配层
  统一用 ICON_INK / ICON_INK_STRONG 显式传色覆盖，实现工具栏/页签/按钮的单色
  墨色风格（详见下方常量说明）。
- 保留 get_icon(name, size, color) 的 color 覆盖能力：调用方显式传色时（如
  蓝底主按钮要白色图标）按传入色渲染，兼容性不受影响。
- 纯内联 SVG + QSvgRenderer 渲染，不依赖外部资源，onefile 打包安全。
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ui.theme import ACCENT_INK, TEXT as ICON_INK_STRONG, TEXT_SUB as ICON_INK

# 单色化图标墨色（单一来源 = ui.theme 文字色，调用方以 get_icon(name, size, color) 覆盖）：
# - ICON_INK        #545c6a：工具栏 / 页签 / 列表操作等普通图标
# - ICON_INK_STRONG #1f2430：总览页动作按钮等需要更重墨色的图标
# - ACCENT_INK      #1d4ed8：唯一例外「生成自解压」强调图标


def svg_to_icon(svg: str, size: int = 20, color: str | None = None) -> QIcon:
    """把内联 SVG 渲染为 QIcon；color 为 None 时用图标自带配色。"""
    if color is not None:
        svg = svg.replace("{c}", color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    renderer.render(p)
    p.end()
    return QIcon(QPixmap.fromImage(img))


# 语义调色板：彩色但不刺眼，明度与主题（#2563eb 强调色）协调
C_FOLDER = "#b45309"   # 文件夹/打开：琥珀金（on 白 3.95:1，图形达 WCAG AA）
C_BLUE = "#2563eb"     # 保存：主题蓝
C_CYAN = "#0891b2"     # 另存为：青
C_RED = "#dc2626"      # 关闭/删除：红
C_GREEN = "#16a34a"    # 测试/添加/成功：绿
C_PURPLE = "#7c3aed"   # 预置/复制：紫
C_ORANGE = "#ea580c"   # 生成自解压：橙
C_SLATE = "#475569"    # 选项/中性：石板灰
C_TEAL = "#0d9488"     # 环境/信息：青绿
C_INDIGO = "#4f46e5"   # 应用/包：靛蓝

PATH = 'viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"'


def _svg(color: str, body: str) -> str:
    # {c} 占位符供调用方显式传色时覆盖；默认用 color。
    return ('<svg %s stroke="{c}">' % PATH).replace("{c}", color) + body + "</svg>"


# 默认彩色；body 中仍以 {c} 保留描边色，便于 color 覆盖。
ICONS = {
    "open": _svg(C_FOLDER, '<path d="M4 6h6l2 2h8v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><path d="M4 6V5a2 2 0 0 1 2-2h4"/>'),
    "save": _svg(C_BLUE, '<path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M8 3v5h7V3"/><rect x="8" y="13" width="8" height="6" rx="1"/>'),
    "saveas": _svg(C_CYAN, '<path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M8 3v5h7V3"/><path d="M12 18l6-6 2 2-6 6h-2z"/>'),
    "close": _svg(C_RED, '<path d="M5 3h14a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M9 9l6 6M15 9l-6 6"/>'),
    "test": _svg(C_GREEN, '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M9 12l2 2 4-4"/>'),
    "preset": _svg(C_PURPLE, '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 9v11"/>'),
    "sfx": _svg(C_ORANGE, '<path d="M12 3l8 4v10l-8 4-8-4V7z"/><path d="M8 10h8M8 14h8"/>'),
    "options": _svg(C_SLATE, '<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.5-2.4 1a7 7 0 0 0-2-1.2L14 3h-4l-.5 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.5 2 1.5a7 7 0 0 0 0 2.4l-2 1.5 2 3.5 2.4-1a7 7 0 0 0 2 1.2L10 21h4l.5-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.5-2-1.5c.1-.4.1-.8.1-1.2z"/>'),
    "add": _svg(C_GREEN, '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>'),
    "edit": _svg(C_FOLDER, '<path d="M4 20l4-1 11-11-3-3L5 16z"/><path d="M13 7l3 3"/>'),
    "delete": _svg(C_RED, '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>'),
    "up": _svg(C_SLATE, '<path d="M12 19V6"/><path d="M6 12l6-6 6 6"/>'),
    "down": _svg(C_SLATE, '<path d="M12 5v13"/><path d="M6 12l6 6 6-6"/>'),
    "folder": _svg(C_FOLDER, '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'),
    "file": _svg(C_BLUE, '<path d="M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v5h4"/>'),
    "info": _svg(C_TEAL, '<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M12 11v5"/>'),
    "key": _svg(C_FOLDER, '<circle cx="8" cy="12" r="4"/><path d="M12 12h9M18 12v3M15 12v2"/>'),
    "image": _svg(C_PURPLE, '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M3 17l5-4 4 3 4-3 5 4"/>'),
    "play": _svg(C_ORANGE, '<circle cx="12" cy="12" r="9"/><path d="M10 9l6 3-6 3z"/>'),
    "app": _svg(C_INDIGO, '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M9 3v4h6V3"/><path d="M9 13l2 2 4-4"/>'),
    "reset": _svg(C_TEAL, '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>'),
    "copy": _svg(C_PURPLE, '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>'),
    "help": _svg(C_BLUE, '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.8.4-1 .9-1 1.7"/><path d="M12 17h.01"/>'),
    "folder_open": _svg(C_FOLDER, '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v1H5"/><path d="M3 7v11a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2l-3-8H3z"/>'),
    "compress": _svg(C_INDIGO, '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M12 3v4M12 17v4"/><path d="M9 7l3-2 3 2M9 17l3 2 3-2"/><path d="M8 12h8"/>'),
    "swap": _svg(C_TEAL, '<path d="M4 7h13l-3-3M20 17H7l3 3"/><path d="M4 7v3M20 17v-3"/>'),
    "package": _svg(C_ORANGE, '<path d="M12 3l8 4v10l-8 4-8-4V7z"/><path d="M12 11v8M4.5 7.5L12 11l7.5-3.5"/><path d="M12 3v4"/>').replace('stroke-width="1.8"', 'stroke-width="2.2"'),
    "shield_check": _svg(C_GREEN, '<path d="M12 3l7 3v5c0 5-3.5 8-7 10-3.5-2-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/>'),
    # 页签校验徽标：实心圆点（error 红 / warn 黄），size 建议 10-12
    "dot_error": '<svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6" fill="{c}"/></svg>'.replace("{c}", C_RED),
    "dot_warn": '<svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6" fill="{c}"/></svg>'.replace("{c}", "#d97706"),
}


def get_icon(name: str, size: int = 20, color: str | None = None) -> QIcon:
    """取图标。color 省略时用语义化默认彩色；显式传入则整体替换为该色。"""
    svg = ICONS[name]
    if color is not None:
        # 默认 SVG 已把 {c} 替换为默认色，覆盖时把所有 stroke 色统一替换。
        svg = svg.replace("stroke=\"%s\"" % _default_color(name), 'stroke="%s"' % color)
    return svg_to_icon(svg, size, None)


def _default_color(name: str) -> str:
    """返回图标默认描边色（供 color 覆盖时定位替换）。"""
    head = ICONS[name].split('stroke="', 1)
    return head[1].split('"', 1)[0] if len(head) > 1 else C_BLUE


def get_tab_icon(name: str, badge: str | None = None, size: int = 16) -> QIcon:
    """页签图标：基础语义图标 + 可选右下角校验徽标点（合成绘制）。

    此前徽标直接 setTabIcon 覆盖基础图标，无问题时又清空，导致用户看不到
    页签图标；现在始终显示基础图标，error/warn 徽标以白描边圆点叠加在
    右下角，两全其美。
    """
    icon = get_icon(name, size)
    if badge not in ("error", "warn"):
        return icon
    pm = icon.pixmap(size, size)
    d = max(7, size * 7 // 12)          # 徽标点直径（16px 图标上约 9px）
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor("#ffffff"))         # 白描边：深浅底上都清晰
    p.setBrush(QColor(C_RED if badge == "error" else "#d97706"))
    p.drawEllipse(size - d - 1, size - d - 1, d, d)
    p.end()
    return QIcon(pm)
