"""标签页基类：BaseTab 抽象 + 列表页基类 ListTabBase。

约定：每页实现 collect(project)/apply(project) 双向同步；
所有可编辑控件的变更信号统一连接自身 changed 信号，由 MainWindow 刷新输出页。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QHBoxLayout, QMenu, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.config_builder import SFXProject
from app.language import TR
from ui.widgets import ListButtons


class BaseTab(QWidget):
    """标签页抽象基类。"""

    changed = Signal()

    def __init__(self, project: SFXProject | None = None, parent=None):
        super().__init__(parent)
        self._project = project

    # ---- 子类必须实现 ----
    def collect(self, project: SFXProject) -> None:
        raise NotImplementedError

    def apply(self, project: SFXProject) -> None:
        raise NotImplementedError

    # ---- 可选覆写 ----
    def reset_defaults(self) -> None:
        self.apply(SFXProject())
        self.changed.emit()

    def _hook(self, signal) -> None:
        """把控件变更信号连到 changed。"""
        signal.connect(self.changed)


def _quote_item(quote: bool) -> QTableWidgetItem:
    item = QTableWidgetItem(TR("yes") if quote else TR("no"))
    item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
    return item


class ListTabBase(BaseTab):
    """列表页基类：左侧竖排操作按钮 + 右侧表格。"""

    columns: list = []          # (标题 TR 键, 取值函数)
    entry_title_add = ""
    entry_title_edit = ""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.buttons = ListButtons()
        self.buttons.buttons["add"].clicked.connect(self.on_add)
        self.buttons.buttons["edit"].clicked.connect(self.on_edit)
        self.buttons.buttons["delete"].clicked.connect(self.on_delete)
        self.buttons.buttons["up"].clicked.connect(lambda: self.on_move(-1))
        self.buttons.buttons["down"].clicked.connect(lambda: self.on_move(1))
        root.addWidget(self.buttons)
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.columns))
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels([TR(k) for k, _ in self.columns])
        # 列头/内容自适应宽度：默认固定列宽会截断中文列头（如"文件/文件夹路径"）；
        # 末列拉伸填满表格右侧空白。关闭点击表头排序：排序只重排视图不动数据
        # 列表，会与 entries() 顺序错位导致编辑错行。
        hdr = self.table.horizontalHeader()
        self.table.setSortingEnabled(False)
        hdr.setSectionResizeMode(QHeaderView.ResizeToContents)
        hdr.setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self.selection_state)
        self.table.cellDoubleClicked.connect(lambda *_: self.on_edit())
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.on_context_menu)
        root.addWidget(self.table, 1)
        # 首次启动即渲染空状态引导（refresh_table 空表时插入提示行），
        # 否则 4 个列表页在触发 apply_all() 前一直是 rowCount=0 的空白网格。
        self.refresh_table()
        self.selection_state()

    # ---- 数据访问 ----
    def entries(self) -> list:
        raise NotImplementedError

    def make_item(self, entry) -> list:
        """entry -> 行单元格列表。"""
        return []

    # ---- 槽 ----
    def on_add(self):
        dlg = self.create_dialog(None)
        if dlg and dlg.result():
            self.entries().append(dlg.entry)
            self.after_change()

    def on_edit(self, *_args):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.entries()):
            return
        dlg = self.create_dialog(self.entries()[row])
        if dlg and dlg.result():
            self.entries()[row] = dlg.entry
            self.after_change()

    def on_delete(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.entries()):
            del self.entries()[row]
            self.after_change()

    def on_move(self, delta: int):
        row = self.table.currentRow()
        lst = self.entries()
        new = row + delta
        if 0 <= row < len(lst) and 0 <= new < len(lst):
            lst[row], lst[new] = lst[new], lst[row]
            self.refresh_table()
            self.table.selectRow(new)
            self.changed.emit()

    def on_context_menu(self, pos):
        menu = QMenu(self)
        act_add = QAction(TR("btn_add"), menu)
        act_edit = QAction(TR("btn_edit"), menu)
        act_del = QAction(TR("btn_del"), menu)
        act_add.triggered.connect(self.on_add)
        act_edit.triggered.connect(self.on_edit)
        act_del.triggered.connect(self.on_delete)
        for a in (act_add, act_edit, act_del):
            menu.addAction(a)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def after_change(self):
        self.refresh_table()
        self.selection_state()
        self.changed.emit()

    def refresh_table(self):
        lst = self.entries()
        if not lst:
            # 空状态：单列提示占据整行，引导用户点击「添加」
            self.table.setRowCount(1)
            cols = max(1, self.table.columnCount())
            if cols > 1:
                self.table.setSpan(0, 0, 1, cols)
            hint = QTableWidgetItem(TR("list_empty_hint"))
            hint.setFlags(Qt.NoItemFlags)  # 不可选，避免误触编辑/删除
            hint.setTextAlignment(Qt.AlignCenter)
            hint.setForeground(QColor("#9aa2b1"))
            self.table.setItem(0, 0, hint)
            return
        self.table.clearSpans()   # 清除空状态合并行
        self.table.setRowCount(len(lst))
        for r, entry in enumerate(lst):
            for c, value in enumerate(self.make_item(entry)):
                item = value if isinstance(value, QTableWidgetItem) \
                    else QTableWidgetItem(str(value))
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.table.setItem(r, c, item)

    def selection_state(self):
        # 空状态提示行不可当作真实条目：必须同时有数据才启用编辑类按钮
        has = self.table.currentRow() >= 0 and bool(self.entries())
        self.buttons.set_enabled("edit", has)
        self.buttons.set_enabled("delete", has)
        row = self.table.currentRow()
        self.buttons.set_enabled("up", has and row > 0)
        self.buttons.set_enabled("down", has and 0 <= row < len(self.entries()) - 1)

    def collect(self, p: SFXProject) -> None:
        pass  # 列表数据直接存于 project 列表

    def apply(self, p: SFXProject) -> None:
        self.refresh_table()
        self.selection_state()

    def reset_defaults(self) -> None:
        # 清空条目列表（保持 list 对象引用被 project 重新持有）
        self.entries().clear()
        self.refresh_table()
        self.changed.emit()
