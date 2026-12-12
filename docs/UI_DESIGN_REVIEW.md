# 7z SFX Builder · UI 设计评审报告

> 评审范围：`ui/theme.py`、`ui/tabs.py`（9 页签）、`ui/main_window.py`、`ui/widgets.py`、`app/language.py`，以及 `build/review/` 下 9 张离屏截图中的 7 张（tab0 主菜单、tab1 标题/文本、tab2 对话框、tab3 运行、tab5 快捷方式、tab7 配置脚本、tab8 自解压文件）。
> tab4 删除 / tab6 环境设置与 tab3/tab5 同源于 `ListTabBase`，结论合并；截图为离屏渲染无中文字体，中文呈方块属正常，本报告只评估布局、间距、层级、对齐与反馈。
> 产出：`build/review/theme_proposed.py`（新版 QSS，纯样式，不改结构/逻辑）。

---

## 一、现状概览

整体是一套成熟的浅色 Fusion + 自定义 QSS 方案：配色统一（`#2563eb` 强调色）、圆角/边框/悬停态齐备，工具栏为「图标 + 文字」双行按钮，9 个页签信息架构清晰（配置类 3 页、列表类 4 页、输出类 1 页、构建类 1 页）。`ListTabBase` 统一了四个列表页的「左侧按钮组 + 右侧表格」范式，`TabSfxFile` 采用「滚动区 + 底部固定操作区」并给出逐项说明，属于已经过深思的设计。**当前问题集中在"视觉层级不够、状态反馈偏弱、空状态缺失"三个层面，而非结构缺陷。**

---

## 二、问题清单（按优先级）

### P0 — 影响核心信息传达

**P0-1　四个列表页空状态是一片纯白网格，没有引导**
- 位置：`ui/tabs.py:418-426`（`refresh_table` 仅 `setRowCount(0)`）；截图 tab3/tab5。
- 为什么是问题：新建工程或清空后，用户看到空白表格 + 四个灰掉的按钮，无从判断"添加是唯一入口""条目从哪来"；空状态是用户第一次接触该功能的关键引导位，目前完全浪费。
- 怎么改：理想方案是空表时渲染引导文案/插图（`QTableWidget` overlay 或占位行）。**本轮约束不改结构/逻辑**，故主题层面先把表格边框、表头、行高做扎实，为后续空状态容器打底；代码片段与建议见第四节。

**P0-2　表格选中行"高饱和蓝底 + 白字"在密集表格中过重、可读性差**
- 位置：`ui/theme.py:190-193`；截图 tab5（10 列快捷方式）。
- 为什么是问题：整行深蓝在 10 列密集数据里形成大片高饱和色块，视觉噪声大；选中态与交替行对比突兀；对色觉障碍与长时间阅读不友好。
- 怎么改：改为**浅蓝底 + 深色文字 + 左侧 2px 强调条**（`ACCENT_SOFT` + `TEXT` + `border-left`），既明确又克制。`theme_proposed.py` 已实现。

**P0-3　自解压文件页四个条目层级扁平，扫读定位困难**
- 位置：`ui/tabs.py:593-669`（4 组「标题 + 勾选 / 说明 / 输入行」同处一个灰色 `QGroupBox`，仅靠间距分隔）；截图 tab8。
- 为什么是问题：输出路径 / 7z 文件 / 模块 / 图标四段结构完全相同、标题字重相同、说明文字同为 12px 灰字，用户无法快速定位"我要改哪一项"；说明文字在宽窗口下摊成一行长句，阅读负担高。
- 怎么改：主题层建立 `h2 / caption` 分级、强化 GroupBox 标题、弱化说明文字；结构层建议后续把每个条目包成独立 `card`（本轮不改结构，故仅样式层缓解）。`_desc_label` 目前用内联 `setStyleSheet` 写死颜色（`ui/tabs.py:736`），会覆盖主题，建议改为 `setObjectName("caption")` 交给主题统一管理。

### P1 — 明显影响效率与质感

**P1-4　页签选中态缺少位置指示条**
- 位置：`ui/theme.py:139-145`。9 个页签仅靠背景/文字色区分，高 DPI 下差异微弱。
- 怎么改：选中态底部 2px 强调色下划线（预留 `border-bottom: 2px transparent` 防尺寸跳变）。已实现。

**P1-5　键盘焦点反馈弱**
- 位置：`ui/theme.py:45-47`（输入框仅 1px 蓝边）、`61-77`（按钮无 focus 态）、`101-112`（ToolButton 无 focus 态）。
- 为什么是问题：Tab 键导航时用户看不见焦点落在哪里，属于无障碍与可操作性缺陷。
- 怎么改：统一为"只换颜色、不改边框宽度"的 focus 规则（避免改变 `minimumSizeHint`），覆盖输入框、按钮、primary、iconBtn、ToolButton、列表项、复选框/单选框。已实现。

**P1-6　复选框选中态依赖 Qt5 内置对勾资源，Qt6/PySide6 下可能不显示**
- 位置：`ui/theme.py:230-234` 的 `image: url(:/qt-project.org/styles/commonstyle/images/standardbutton-apply-16.png)`。
- 为什么是问题：该 qrc 路径属于 Qt5 commonstyle 资源，Qt6 精简后不保证存在；一旦缺失，勾选框只剩边框，"选没选中"完全看不出。
- 怎么改：移除该 image 引用，改用强调色纯色填充 + hover/pressed/disabled 全套状态表达。已实现（取舍见第四节风险 3）。

**P1-7　表格行高与表头偏小，列头与首行内容挤压**
- 位置：`ui/theme.py:187-205`。截图 tab3/tab5 表头与数据行几乎连在一起。
- 怎么改：`QTableView::item { padding: 6px 8px; border-bottom }`、表头 `padding: 7px 8px` + 深色底边 + hover；选中行改 P0-2 方案。已实现。

**P1-8　配置脚本页只读区与可编辑区视觉无差别**
- 位置：`ui/tabs.py:528-531`（`QPlainTextEdit.setReadOnly(True)`）；截图 tab7 是一整块纯白板。
- 为什么是问题：用户可能误以为可编辑，或无法把它和"配置文本/代码"关联起来。
- 怎么改：`QPlainTextEdit[readOnly="true"]` 加浅底 + 等宽字体（Consolas），不改 font-size。已实现。

**P1-9　对话框页右侧编辑器空状态无提示**
- 位置：`ui/tabs.py:282-285`；截图 tab2 右侧完全空白。
- 为什么是问题：首次进入不知道该在右侧输入什么、输入内容对应左侧哪一项。
- 怎么改：需代码配合设 placeholder / 空状态标签（同 P0-1）；主题层已让 sidebar 选中态更清晰（`ACCENT_SOFT` 底 + 左侧强调条）以强化"左选右编"映射。

### P2 — 打磨与一致性

**P2-10　主菜单页底部大片留白、视觉重心偏上**（`ui/tabs.py:169` `addStretch(1)`；截图 tab0）。可滚动页留白属合理妥协，主题不改结构；建议后续收敛 SpinBox 宽度、表单改两列提升密度。

**P2-11　语义色未统一，_dialogs 中硬编码颜色**（`ui/widgets.py:118-121` 的 `#16a34a/#d97706/#dc2626`，`ui/dialogs/sfx_options_dialog.py:221`）。主题已新增 `SUCCESS/WARN/DANGER` 常量与 `QLabel/QPushButton#success/#warn/#danger` 选择器，建议后续把内联色值替换为主题常量。

**P2-12　按钮质感与 pressed 反馈偏弱**（`ui/theme.py:61-91`）。primary 与次级仅靠颜色区分，`pressed` 只是浅灰底。已补全 hover/pressed/focus/disabled 四态，primary 更饱满。

**P2-13　iconPreview 空状态是灰色方块，缺少"待放置图标"语义**（`ui/theme.py:96-100`）。已改为浅底 + 更深虚线边框。

---

## 三、设计改进说明（对应 theme_proposed.py）

| 维度 | 具体改进 |
|---|---|
| 排版层级 | 新增 `h1` 18px/700、`h2` 15px/600、`section` 12px/700、`caption` 12px 次级色；**全局 13px 保持不变**，避免 `minimumSizeHint` 变化引发布局挤压 |
| 页签 | 选中态底部 2px 强调色下划线；hover 态浅蓝底 + 底边提示；预留同宽边框，选中不抖动 |
| 焦点可见性 | 输入框/按钮/primary/iconBtn/ToolButton/列表项/复选框/单选框统一 focus 强调色，全部"只换颜色不涨边框" |
| 表格 | 行 padding 6px 8px；表头加深底边 + hover；选中行浅蓝底 + 深色字 + 左侧强调条；补 `QTableCornerButton::section` |
| 按钮 | primary 四态完整、圆角 7px、字重 700；danger 从"仅 hover"扩为完整四态；新增 success/warn；iconBtn hover/focus 可见 |
| 复选/单选 | indicator 全套 hover/checked/disabled/focus 态；移除失效的 Qt5 qrc 对勾资源 |
| 语义色 | 新增 `SUCCESS/WARN/DANGER` + 三种 soft 底，配套 QLabel/QPushButton 选择器 |
| 只读文本 | `[readOnly="true"]` 浅底 + 等宽字体，强化"配置脚本"语义 |
| 侧边栏 | 选中态由纯蓝底改浅蓝底 + 左侧强调条，hover/focus 更柔和 |
| 兼容 | 保留全部原有 objectName 选择器（card/h1/section/primary/danger/iconBtn/iconPreview/sidebar）与全部常量；新增常量不破坏 `from ui.theme import ACCENT/TEXT_SUB/QSS` |

---

## 四、落地建议与风险点

1. **替换方式**：将 `build/review/theme_proposed.py` 覆盖 `ui/theme.py` 即可；`main.py:87` 的 `app.setStyleSheet(QSS)` 与 `widgets.py:12`/`tabs.py:26` 的常量导入均无需改动。建议先备份原 `theme.py`。
2. **尺寸回归（高优先级）**：`main_window.py:202-229` 按各页 `minimumSizeHint` 计算窗口最小尺寸。本主题中 `QCheckBox{padding:2px 0}`、`QTableView::item{padding:6px 8px}`、`QTabBar::tab` 的 2px 底边可能增大最小高度/宽度。**替换后必须重新离屏渲染 9 页并对比窗口尺寸**；若窗口被撑大，优先回退这两处 padding。
3. **复选框无对勾的取舍**：移除失效 qrc 后，选中态是"蓝色填充方块"而非"蓝底白勾"。若团队要求保留对勾，需要引入随包 SVG/qrc，与"不引入外部图片资源"约束冲突——请确认接受当前扁平方案。
4. **属性选择器与箭头绘制需实测**：`QPlainTextEdit[readOnly="true"]` 的命中、`QComboBox::down-arrow` 用 border 画三角（已设 `image: none`）在目标 PySide6 版本上的表现，建议离屏截图确认；异常则回退原 `drop-down`/默认箭头写法。
5. **页签下划线与 pane 缝隙**：`QTabBar::tab:selected` 的 2px 底边覆盖了原 `border-bottom-color: SURFACE` 的融合效果，配合 `QTabWidget::pane{top:-1px}` 可能出现 1px 缝隙，需截图复核，必要时把 pane 的 `top` 调为 `-2px`。
6. **空状态不是主题能独立解决的**：P0-1 / P1-9 的引导文案需在 `refresh_table()` 与 `TabDialogs.__init__` 增加占位控件。本轮遵守"不改结构/逻辑"约束未动代码；如需一并解决请另行授权。
7. **内联样式覆盖**：`ui/tabs.py:736` 等处用 `setStyleSheet` 写死颜色/字号，会覆盖主题；建议后续统一改为 `setObjectName("caption")` 等，让语义色/层级真正生效。
