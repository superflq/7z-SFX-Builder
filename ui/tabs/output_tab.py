"""配置脚本输出页：只读展示 + 行数统计 + 复制按钮。"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from app.language import TR
from ui.cfg_highlighter import CfgHighlighter
from ui.icons import ICON_INK, get_icon
from ui.tabs.base import BaseTab


class TabOutput(BaseTab):
    """输出页：只读展示 basic 配置 + 复制按钮。"""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)
        # 顶部工具行：标题 + 行数统计 + 复制按钮，代码区不再孤悬
        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel(TR("tab_output"))
        title.setObjectName("h2")
        head.addWidget(title)
        self.stat = QLabel("")
        self.stat.setObjectName("caption")
        head.addWidget(self.stat)
        head.addStretch(1)
        btn = QPushButton(TR("btn_copy"))
        btn.setIcon(get_icon("copy", 16, ICON_INK))
        btn.clicked.connect(self.on_copy)
        head.addWidget(btn)
        root.addLayout(head)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        # 空态引导：未生成/未打开配置时提示此处将展示的内容
        self.text.setPlaceholderText(TR("output_placeholder"))
        # 配置脚本语法高亮（只读展示，随 setPlainText 自动重染）
        self.highlighter = CfgHighlighter(self.text.document())
        root.addWidget(self.text, 1)

    def on_copy(self):
        QApplication.clipboard().setText(self.text.toPlainText())

    def set_text(self, basic: str):
        self.text.setPlainText(basic)
        n = basic.count("\n") + 1 if basic else 0
        self.stat.setText(TR("output_lines", n))

    def collect(self, p) -> None:
        pass

    def apply(self, p) -> None:
        pass
