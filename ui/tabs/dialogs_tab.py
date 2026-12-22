"""对话框页：6 分类文本编辑（左侧分类列表 + 右侧编辑卡片）。"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QPlainTextEdit, QVBoxLayout, QWidget,
)

from app.language import TR
from ui.tabs.base import BaseTab

DIALOG_FIELDS = [("begin_prompt", "dlg_begin"), ("extract_path_text", "dlg_xpath"),
                 ("extract_dialog_text", "dlg_extract"), ("cancel_prompt", "dlg_cancel"),
                 ("finish_message", "dlg_finish"), ("help_text", "dlg_help")]


class TabDialogs(BaseTab):
    """对话框页：6 分类文本 + 测试。"""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        self.window_ref = None  # 由 MainWindow 注入
        self._texts = {}
        self._cur = 0
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.list = QListWidget()
        self.list.setObjectName("sidebar")
        self.list.setFixedWidth(170)
        for _, key in DIALOG_FIELDS:
            self.list.addItem(TR(key))
        self.list.currentRowChanged.connect(self.on_switch)
        left = QVBoxLayout()
        left.addWidget(self.list, 1)
        root.addLayout(left)
        right = QVBoxLayout()
        right.setSpacing(8)
        self.right_title = QLabel(TR(DIALOG_FIELDS[0][1]))
        self.right_title.setObjectName("h2")
        right.addWidget(self.right_title)
        card = QWidget()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(16, 16, 16, 16)
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText(TR("dialog_empty_hint", TR(DIALOG_FIELDS[0][1])))
        self.edit.textChanged.connect(self._on_text_changed)
        card_lay.addWidget(self.edit)
        right.addWidget(card, 1)
        root.addLayout(right, 1)

    def _on_text_changed(self):
        if 0 <= self._cur < len(DIALOG_FIELDS):
            self._texts[DIALOG_FIELDS[self._cur][0]] = self.edit.toPlainText()
        self.changed.emit()

    def on_switch(self, row: int):
        if row < 0:
            return
        # 暂存当前文本
        if 0 <= self._cur < len(DIALOG_FIELDS):
            self._texts[DIALOG_FIELDS[self._cur][0]] = self.edit.toPlainText()
        self._cur = row
        self.right_title.setText(TR(DIALOG_FIELDS[row][1]))
        self.edit.blockSignals(True)
        self.edit.setPlainText(self._texts.get(DIALOG_FIELDS[row][0], ""))
        self.edit.setPlaceholderText(TR("dialog_empty_hint", TR(DIALOG_FIELDS[row][1])))
        self.edit.blockSignals(False)

    def collect(self, p) -> None:
        # 编辑区当前文本已实时暂存，全量写回
        if 0 <= self._cur < len(DIALOG_FIELDS):
            self._texts[DIALOG_FIELDS[self._cur][0]] = self.edit.toPlainText()
        for attr, _ in DIALOG_FIELDS:
            setattr(p, attr, self._texts.get(attr, ""))

    def apply(self, p) -> None:
        self._texts = {attr: getattr(p, attr) for attr, _ in DIALOG_FIELDS}
        self.list.blockSignals(True)
        self.list.setCurrentRow(self._cur)
        self.list.blockSignals(False)
        self.edit.blockSignals(True)
        self.edit.setPlainText(self._texts.get(DIALOG_FIELDS[self._cur][0], ""))
        self.edit.blockSignals(False)
