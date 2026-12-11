"""内联 SVG 图标集（现代化线性图标，遵循当前主题色）。"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def svg_to_icon(svg: str, size: int = 20, color: str = "#2563eb") -> QIcon:
    """把内联 SVG 渲染为 QIcon（先做颜色替换）。"""
    svg = svg.replace("{c}", color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    renderer.render(p)
    p.end()
    return QIcon(QPixmap.fromImage(img))


_S = '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
_E = "</svg>"

ICONS = {
    "open": _S + '<path d="M4 6h6l2 2h8v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><path d="M4 6V5a2 2 0 0 1 2-2h4"/>' + _E,
    "save": _S + '<path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M8 3v5h7V3"/><rect x="8" y="13" width="8" height="6" rx="1"/>' + _E,
    "saveas": _S + '<path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M8 3v5h7V3"/><path d="M12 18l6-6 2 2-6 6h-2z"/>' + _E,
    "close": _S + '<path d="M5 3h14a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M9 9l6 6M15 9l-6 6"/>' + _E,
    "test": _S + '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M9 12l2 2 4-4"/>' + _E,
    "preset": _S + '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 9v11"/>' + _E,
    "sfx": _S + '<path d="M12 3l8 4v10l-8 4-8-4V7z"/><path d="M8 10h8M8 14h8"/>' + _E,
    "options": _S + '<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.5-2.4 1a7 7 0 0 0-2-1.2L14 3h-4l-.5 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.5 2 1.5a7 7 0 0 0 0 2.4l-2 1.5 2 3.5 2.4-1a7 7 0 0 0 2 1.2L10 21h4l.5-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.5-2-1.5c.1-.4.1-.8.1-1.2z"/>' + _E,
    "add": _S + '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>' + _E,
    "edit": _S + '<path d="M4 20l4-1 11-11-3-3L5 16z"/><path d="M13 7l3 3"/>' + _E,
    "delete": _S + '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>' + _E,
    "up": _S + '<path d="M12 19V6"/><path d="M6 12l6-6 6 6"/>' + _E,
    "down": _S + '<path d="M12 5v13"/><path d="M6 12l6 6 6-6"/>' + _E,
    "folder": _S + '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>' + _E,
    "file": _S + '<path d="M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v5h4"/>' + _E,
    "info": _S + '<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M12 11v5"/>' + _E,
    "key": _S + '<circle cx="8" cy="12" r="4"/><path d="M12 12h9M18 12v3M15 12v2"/>' + _E,
    "image": _S + '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M3 17l5-4 4 3 4-3 5 4"/>' + _E,
    "play": _S + '<circle cx="12" cy="12" r="9"/><path d="M10 9l6 3-6 3z"/>' + _E,
    "app": _S + '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M9 3v4h6V3"/><path d="M9 13l2 2 4-4"/>' + _E,
    "reset": _S + '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>' + _E,
    "copy": _S + '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>' + _E,
    "help": _S + '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.8.4-1 .9-1 1.7"/><path d="M12 17h.01"/>' + _E,
    "folder_open": _S + '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v1H5"/><path d="M3 7v11a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2l-3-8H3z"/>' + _E,
    "compress": _S + '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M12 3v4M12 17v4"/><path d="M9 7l3-2 3 2M9 17l3 2 3-2"/><path d="M8 12h8"/>' + _E,
    "swap": _S + '<path d="M4 7h13l-3-3M20 17H7l3 3"/><path d="M4 7v3M20 17v-3"/>' + _E,
    "package": _S.replace('stroke-width="1.8"', 'stroke-width="2.2"') + '<path d="M12 3l8 4v10l-8 4-8-4V7z"/><path d="M12 11v8M4.5 7.5L12 11l7.5-3.5"/><path d="M12 3v4"/>' + _E,
    "shield_check": _S + '<path d="M12 3l7 3v5c0 5-3.5 8-7 10-3.5-2-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/>' + _E,
}


def get_icon(name: str, size: int = 20, color: str = "#2563eb") -> QIcon:
    return svg_to_icon(ICONS[name], size, color)
