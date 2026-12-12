# v3.1.0.5 验证报告

> 验证人：严过关（QA）｜轮次：Round 1（发现 1 处源码行为缺口，待工程师修复后 Round 2 回归）
> 范围：本轮 4 处未提交改动（`app/language.py`、`ui/tabs.py`、`ui/theme.py`、`docs/UI_DESIGN_REVIEW.md`）+ 历史修复需求 + 全量回归 + 离屏几何
> 环境：Python 3.13.14 / PySide6 6.12.1 / pytest 9.2.0；图形走 `QT_QPA_PLATFORM=offscreen`
> 说明：离屏环境无中文字体，截图中中文呈方块属**环境限制**，不作为缺陷判定依据；本报告只评估布局、层级、对齐、状态与行为。

---

## 一、结论（Round 2 最终）

**通过（GO）——建议发布 v3.1.0.5。**

- Round 1（修复前）：结论"有条件通过"，发现唯一 P1 缺口「首次启动 4 个列表页空状态引导不显示」，已路由工程师，**QA 未改源码**。
- Round 2（修复后）：`ui/tabs.py` 的 `ListTabBase.__init__` 在 `selection_state()` 前补 `self.refresh_table()`（+2 行注释）。QA 独立复现 **4/4 PASS**，全量测试 **43 passed + 17 subtests passed**，断言 **15/15 PASS**、对话框 **16/16 PASS**、几何与修复前完全一致、中英文 `app_title` 均为 **v3.1.0.5**。**无新增问题。**
- 本轮 UI 改版主题方案在 `ui/theme.py` 中定义完整，表格选中行降噪、只读文本框区分经像素采样确认真实生效；历史修复需求 B1–B8 全部无回归。
- 剩余 P2/P3 为已知限制/后续优化项，**不阻塞发布**。

---

## 二、测试统计

| 项目 | Round 1（修复前） | Round 2（修复后） |
|---|---|---|
| `python -m pytest tests/ -q` | 43 passed, 17 subtests（11.09s） | **43 passed, 17 subtests passed（10.73s）**，0 失败 |
| 本轮改动断言（15 项） | 7 PASS / 8 FAIL（同一 P1 根因：4 页 × 2 断言） | **15/15 PASS** |
| 首次启动空状态复现 | 4 页 rowCount=0 | **4/4 PASS**：rowCount=1、文本正确、`flags=0`、选中提示行后编辑/删除仍禁用 |
| 有数据工程首次构造 | 未单测 | **4/4 PASS**：显示真实数据（RunProgram/Delete/Shortcut/K），非提示行 |
| 空→填→清空数据流 | 未单测 | **4/4 stable**：提示→数据→提示，无残留，`flags=0`、按钮状态正确 |
| `app_title` 版本号 | v3.1.0.3 | **中英文均 v3.1.0.5** |
| 对话框实例化冒烟 | 16/16 PASS | **16/16 PASS** |
| 离屏渲染 | 9 页签 × 新旧主题 + 9 窗口 × 新旧主题，**无崩溃** | 同左（修复后重渲染，截图已更新） |
| 几何回归 | 8/9 页签 Δ0，`TabSfxFile` +1px；窗口 780×538→780×541 / 748×537→748×540 | **与修复前完全一致**（780×541 / 748×540），`refresh_table()` 构造期调用未撑大窗口 |
| 像素采样 | 只读框 `#ffffff`→`#fbfcfe`；选中行 `#2563eb`→`#eaf0ff`；表头高 30→32px | 同左 |

---

## 三、A 组：本轮 UI 改版逐条结果

### A1 `ui/theme.py` — 评审方案落地

| # | 检查项 | 结果 | 证据 |
|---|---|---|---|
| A1-1 | 排版层级 h1/h2/section/caption | ✅（定义完整）⚠️（应用受限） | `theme.py:58-76` 定义 h1 18px/700、h2 15px/600、section 12px/700、caption 12px 次级色，全局 13px 未变。但全仓库**无任何控件**调用 `setObjectName("h2"/"caption")`，`ui/tabs.py:750` 的 `_desc_label` 仍以内联 `setStyleSheet("color:#6b7280; font-size:12px; ...")` 写死样式并覆盖主题 → 见问题 P2 |
| A1-2 | 页签选中 2px 下划线 | ✅ | `theme.py:314-338`：常态 `border-bottom:2px solid transparent` 预留、选中 `2px solid #2563eb`、hover/focus 态齐全；`VERIFY_NEW_window_tab0.png` 首个页签底部蓝线清晰，无 1px 缝隙 |
| A1-3 | focus 可见（只换色不涨边框） | ✅ | `theme.py:97-102`（输入框）、`173-176`（按钮）、`200-202`（primary）、`234-236`（iconBtn）、`258-260`（ToolButton）、`364-366`（列表项）、`432-434`（复选框）均为换色规则；几何 Δ0 佐证无尺寸跳变 |
| A1-4 | 表格选中行降噪 | ✅ | `theme.py:352-360`（浅蓝底+深色字+左 2px 强调条）。像素采样 OLD `#2563eb`（高饱和蓝底）→ NEW `#eaf0ff`（浅蓝底） |
| A1-5 | 复选框 Qt6 稳定态 | ✅ | `theme.py:409-434`：移除失效 qrc 对勾、`image:none`、补 hover/checked:hover/disabled/focus 全套；选中态为纯色填充（评审第四节风险 3 已确认取舍） |
| A1-6 | 语义色 success/warn/danger | ✅（定义完整）⚠️（无控件引用） | `theme.py:36-42,77-79,208-224` 常量与 QLabel/QPushButton 选择器齐备；当前 UI 无控件使用这些 objectName，属评审"后续替换内联色值"范围 |
| A1-7 | 只读文本框区分 | ✅ | `theme.py:122-127` 浅底+Consolas；像素采样 `#ffffff`→`#fbfcfe`（`VERIFY_NEW_tab7_TabOutput.png`） |
| A1-8 | 向后兼容 | ✅ | 原有常量与 `card/h1/section/primary/danger/iconBtn/iconPreview/sidebar` 选择器全部保留；`main.py:87` 无需改动；全量测试通过 |

### A2 `ui/tabs.py` — 两处空状态改动

| # | 检查项 | 结果 | 证据 |
|---|---|---|---|
| A2-1 | `TabDialogs` 编辑器 placeholder 随分类更新 | ✅ | `tabs.py:283`（初始）与 `302`（切换时）均调用 `TR("dialog_empty_hint", TR(DIALOG_FIELDS[row][1]))`；断言 2/2 PASS；`VERIFY_NEW_tab2_TabDialogs.png` 右栏顶部可见占位文字 |
| A2-2 | `ListTabBase.refresh_table()` 空列表提示行 | ✅（R2 修复后） | `tabs.py:422-434` 逻辑正确；R1 发现首次启动 `rowCount=0`，工程师在 `__init__` 补 `self.refresh_table()` 后 R2 复现 **4/4 PASS**：`rowCount=1`、文本正确、`flags=0`；`apply_all()` 后及空→填→清空全链路均正确 → P1 已闭环 |
| A2-3 | `selection_state()` 的 `bool(self.entries())` 守卫 | ✅ | `tabs.py:443`；空状态 4 页按钮状态断言全 PASS；填充真实条目并选中后 edit/delete=True、up/down=False，正常分支未回归 |

### A3 `app/language.py` — 新增键与占位符

| # | 检查项 | 结果 | 证据 |
|---|---|---|---|
| A3-1 | 中英文 `dialog_empty_hint`/`list_empty_hint` 与 `{0}` | ✅ | `language.py:87-88`（中文）/`328-329`（英文）各新增 2 键；中文占位符使用 `{0}`、英文亦为 `{0}`；`TR("dialog_empty_hint", 分类名)` 实跑渲染正确，切换分类后随分类名更新 |

---

## 四、B 组：历史修复需求逐条核对

| # | 需求 | 结果 | 证据 |
|---|---|---|---|
| B1 | 打开文件多格式过滤 + 分支 + 拖放 | ✅ | `language.py:208/436`：6 种格式 `*.txt *.exe *.7z *.001 *.sfx *.ini` 全覆盖（空格分隔为 `QFileDialog` 标准语法，与分号等价）。`main_window.py:318-335`：.7z/.001→SFX 页压缩包、.sfx→模块、其余→`_open_config`。`main_window.py:491-502`：拖放接受同一扩展名集合并走相同分支 |
| B2 | 主界面「待打包文件」已移除 | ✅ | `ui/tabs.py` 全文无 `list_files`/`on_add_files`；仅 `ui/dialogs/archive_edit_dialog.py` 内部保留清单控件（设计上由"压缩文件的修改"对话框管理，符合预期） |
| B3 | 当前 ini 显示状态栏、无重复图标按钮 | ✅ | `main_window.py:186-191` 状态栏仅 1 个 `status_label`；`_set_status()`（`284-285`）在打开/保存/关闭等路径均调用；全仓库无 `btn_reset_tab`/`btn_copy_cfg` |
| B4 | 当前 ico 有显示位置 | ✅ | `tabs.py:675-679` 预览控件固定 40×40；`_update_icon_preview()`（`851-857`）绘制 36×36 像素图，路径有效时显示 |
| B5 | 测试文本功能全链路去除 | ✅ | 全部 `*.py` 中无 `tb_test`/`on_test`/`TEST_CMDS`/`run_test`；`btn_run_test` 仅为"运行已生成 SFX 输出文件"的合法功能键，与测试文本无关。`v3.1.0.2` 曾存在 `btn_test`/`on_test`，`v3.1.0.3` 起已移除 |
| B6 | 工具栏图标+文字、含「文件」入口 | ✅ | `main_window.py:173-184`：7 个动作全部 `setToolButtonStyle(Qt.ToolButtonTextUnderIcon)`；`VERIFY_NEW_window_tab0.png` 可见双行按钮。菜单栏 `menu_file`（`113`）为「文件」入口，含打开/重新载入/保存/另存/关闭/MRU/退出 |
| B7 | 主页链接 | ✅ | `main_window.py:28` `SITE_URL = "https://github.com/superflq/7z-SFX-Builder"`，`153-155` 帮助菜单「主页」动作调用 `webbrowser.open(SITE_URL)` |
| B8 | v3.1.0.1/.2 历史内容冒烟 | ✅ | 高级指令组：`ui/` 下无 `grp_advanced` 引用（仅 `language.py` 翻译键残留）；对话框页测试按钮：`v3.1.0.2` 确有分隔线+按钮，`v3.1.0.3` 起按 B5 需求移除，当前无按钮属预期；列表按钮图标带文字：`widgets.py:118-128`；重复配置文件块已合并至底部「当前配置脚本」行：`tabs.py:715-728` |

---

## 五、C 组：回归测试与几何验证

| # | 检查项 | 结果 | 证据 |
|---|---|---|---|
| C1 | 完整测试套件 | ✅ | `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q` → `43 passed, 17 subtests passed in 11.09s`。环境初始缺少 pytest/PySide6，已通过官方 PyPI 安装补齐（未改任何产品源码） |
| C2-1 | 真实主题 QSS 离屏重渲染 9 页签 | ✅ | `build/review/verify_ui_v3105.py` 用 `ui.theme.QSS` 渲染 `VERIFY_NEW_tab0..8_*.png` 与 `VERIFY_NEW_window_tab0..8.png`，9 页切换无异常；原始基线截图 `VERIFY_OLD_*` 同源生成 |
| C2-2 | 窗口/页签最小尺寸未被撑大 | ✅ | `main_window.py:202-229` 的 `sizeHint()/minimumSizeHint()` 实测：8/9 页签 Δ0，`TabSfxFile` 高度 174→175（+1）；未裁剪最小尺寸 `780×538`→`780×541`（+3px 高），实际窗口最小 `748×537`→`748×540`。增幅 <1%，无布局挤压或裁切，无需回退 padding |
| C2-3 | 空状态提示可见 | ✅（R2 修复后） | 修复前首次启动无提示；R2 首次启动 4 页 `rowCount=1`、提示可见、`flags=0`、选中提示行后按钮仍禁用。`VERIFY_NEW_empty_hint.png` 已按修复后代码重渲染。提示仅在第 0 列未跨列属 P3 轻微视觉，不影响功能 |
| C3 | 9 页签 + 所有对话框实例化冒烟 | ✅ | 9 页签 `MainWindow` 装配 `tabwidget.count()==9`；16/16 对话框实例化通过（详见 `VERIFY_result.json` 的 `dialogs` 段） |

---

## 六、Round 2 回归明细（修复后）

> 工程师修复：`ui/tabs.py` 的 `ListTabBase.__init__` 在 `self.selection_state()` 前补 `self.refresh_table()`（+2 行注释）；`app/language.py` 两处 `app_title` 版本号 v3.1.0.3→v3.1.0.5；新增 `docs/RELEASE_NOTES_v3105.md`。QA 全程未改产品源码。

### A. P1 修复确认（4/4 PASS）

| 页签 | rowCount | item(0,0).text() | flags | 选中提示行后按钮 `[add,edit,delete,up,down]` |
|---|---|---|---|---|
| TabRun / TabDelete / TabShortcuts / TabEnv | 1 | 暂无条目。点击左侧「添加」按钮开始。 | 0（`Qt.NoItemFlags`） | `[True, False, False, False, False]` |

说明：`table.selectRow(0)` 程序化选择后 `currentRow()==0`，但 `selection_state()` 的 `bool(self.entries())` 守卫生效，编辑/删除/上移/下移**保持禁用**——正是该守卫防止了空状态行误启用按钮。

### B. 边界与副作用（全部 PASS）

- **几何无变化**：9 页签 `minimumSizeHint()` 与 R1 完全相同（8 个 Δ0，仅 `TabSfxFile` 174→175）；未裁剪窗口最小 `780×541`、实际窗口最小 `748×540`，与修复前一致；相对主题改版前基线 `780×538 / 748×537` 仍仅 +3px（主题带来，非本次修复引入）。
- **有数据工程首次构造**：注入含 4 条条目的 `SFXProject` 后创建 `MainWindow`，4 页 `rowCount=1` 且首格分别为 `RunProgram` / `Delete` / `Shortcut` / `K`，`is_hint=False`——显示真实数据而非提示行。
- **空→填→清空**：4 页 `stable=True`。提示行 → 真实数据（选中后 edit/delete 启用、up/down 禁用）→ 清空后恢复提示行、`flags=0`、按钮回到 `[True,False,False,False,False]`，无残留数据或提示行叠加。

### C. 全量回归

`QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q` → **43 passed, 17 subtests passed in 10.73s**，0 失败。断言 15/15、对话框 16/16、离屏重渲染无崩溃。

### D. 版本号实跑

- 中文：`7z SFX Builder v3.1.0.5 (Python 版)` ✅
- 英文：`7z SFX Builder v3.1.0.5 (Python Edition)` ✅

证据：`build/review/VERIFY_round2_result.json`、`build/review/verify_round2.py`；修复后截图与断言见 `build/review/VERIFY_result.json` 及 `VERIFY_NEW_*.png`。

---

## 七、发现的问题清单（按严重度）

### P1 — 首次启动列表页空状态引导不显示【已修复，Round 2 验证通过】

- **位置**：`ui/main_window.py:33-53`（`MainWindow.__init__` 未调用 `apply_all()`）；`ui/tabs.py:329-361`（`ListTabBase.__init__` 末尾只调用 `self.selection_state()`，未调用 `self.refresh_table()`）
- **现象**：全新启动程序（未打开任何配置文件），切到「运行」「删除」「快捷方式」「环境设置」任一页，表格为 `rowCount=0` 的空白网格，看不到新加的 `list_empty_hint` 引导文案；执行"打开文件→关闭文件"或任意触发 `apply_all()` 的操作后，`rowCount` 变为 1、提示才出现。
- **复现**：
  ```bash
  QT_QPA_PLATFORM=offscreen python -c "
  import sys; sys.path.insert(0,'.')
  from PySide6.QtWidgets import QApplication
  from app.settings import Settings
  from ui.main_window import MainWindow
  from ui.tabs import ListTabBase
  app=QApplication([]); w=MainWindow('..', Settings('../Settings.ini'))
  print([ (type(t).__name__, t.table.rowCount()) for t in w.tabs_widgets if isinstance(t,ListTabBase)])
  # 实际: [('TabRun',0),('TabDelete',0),('TabShortcuts',0),('TabEnv',0)]
  # 期望: 每个 rowCount=1 且 item(0,0).text()=='暂无条目。点击左侧「添加」按钮开始。'
  w.apply_all()  # 此后 rowCount 才为 1
  "
  ```
- **影响**：评审报告 P0-1 的核心场景（"新建工程或清空后，用户第一次接触该功能"）在首次启动时未生效；功能本身不受影响，添加按钮可用。
- **修复建议（最小改动，供工程师参考）**：在 `ui/tabs.py` 的 `ListTabBase.__init__` 末尾 `self.selection_state()` 前补一行 `self.refresh_table()`；或在 `MainWindow.__init__` 装配完成后调用 `apply_all()`（需注意 `dirty` 标记与 `_loading` 屏蔽）。QA 未修改任何产品源码。
- **Round 2 闭环**：工程师采纳最小方案（补 `self.refresh_table()` + 2 行注释），QA 独立复现 4/4 PASS、43 项测试通过、几何与修复前一致、空→填→清空稳定。**该问题已关闭，不再是发布阻碍。**

### P2 — 新增 h2/caption/语义色选择器当前无控件引用（已知限制，非本轮回归）

- **位置**：`ui/theme.py:63-79,221-224`（选择器定义）；`ui/tabs.py:746-751`（`_desc_label` 仍用内联 `setStyleSheet`）
- **现象**：主题层新增的 `h2`/`caption`/`success`/`warn`/`danger` objectName 选择器在全仓库无对应 `setObjectName(...)` 调用，SFX 页四段说明文字仍走内联灰字，主题排版层级未作用于该页。这与评审报告"本轮不改结构、结构层建议后续"的约定一致，但会影响"层级扁平"问题（P0-3）的实际改善程度。
- **建议**：后续将 `_desc_label` 等内联样式统一改为 `setObjectName("caption")`，把颜色/字号交还主题管理。

### P3 — 空状态提示未跨列居中（轻微视觉）

- **位置**：`ui/tabs.py:424-431`
- **现象**：提示仅 `setItem(0, 0, hint)`，未跨列；`TabShortcuts` 有 10 列，提示文字挤在最左列且靠左对齐，`Qt.AlignCenter` 只在第 0 单元格内生效。`VERIFY_NEW_empty_hint.png` 可见。
- **建议**：在 `setItem` 后补 `self.table.setSpan(0, 0, 1, self.table.columnCount())`。不影响功能。

### P3 — 轻微遗留（不影响发布）

- `ui/tabs.py:15` 仍导入 `QFrame`（测试按钮移除后已无引用）；`ui/tabs.py:262` 类 docstring 仍写"6 分类文本 + 测试"。均为表述/清理问题。
- `app/language.py:213/440` 仍保留 `grp_advanced` 翻译键（UI 已不使用）。

### 信息项 — 主题几何 +3px

- 窗口最小高度 537→540（+3px），源于 `QCheckBox{padding:2px 0}` 与 `QTableView::item{padding:6px 8px}`。远低于"撑大"阈值，不触发评审第四节的回退建议。

---

## 八、发布建议

**GO — 同意发布 v3.1.0.5。**

1. P1 已按最小方案修复并通过 Round 2 全部回归（A/B/C/D 四项均 PASS），**无遗留发布阻碍**。
2. P2（新增 h2/caption/语义色选择器无控件引用）与 P3（空状态提示未跨列、少量残留 import/docstring/翻译键）列入 v3.1.0.6 优化清单，**不阻塞本次发布**。
3. 主题几何仅 +3px 窗口高度，符合评审第四节的容忍范围，无需回退 padding。
4. 发布前请确认 `docs/RELEASE_NOTES_v3105.md` 与 `app_title` 版本号（中英文均 v3.1.0.5）一致——QA 已实跑验证后者。
5. 两轮 QA 均未修改任何 `app/`、`ui/` 产品源码，未执行 `git commit/tag/push`。验证脚本、JSON 结果与截图均在 `build/review/`，报告在 `docs/`。

## 附录：证据文件

- `docs/UI_DESIGN_REVIEW.md` — 本轮主题方案来源（第三、四节）
- `build/review/verify_ui_v3105.py` — R1/R2 验证脚本（新旧主题几何对比 + 断言 + 冒烟；R2 修复测试脚本自身的 ItemFlag 转 int 问题）
- `build/review/VERIFY_result.json` — R2 修复后全部断言（15/15 PASS）/对话框（16/16 PASS）/几何结构化结果
- `build/review/verify_round2.py` — R2 边界与副作用验证脚本（首次启动、有数据构造、空→填→清空、版本号）
- `build/review/VERIFY_round2_result.json` — R2 A/B/C/D 四组结构化结果
- `build/review/VERIFY_OLD_tab*.png` / `VERIFY_NEW_tab*.png` — 9 页签新旧主题对照
- `build/review/VERIFY_NEW_window_tab*.png` — 含工具栏/页签栏的完整窗口
- `build/review/VERIFY_NEW_empty_hint.png` — `apply_all()` 后列表空状态提示
- `build/review/_qa_theme_old.py` — `git show HEAD:ui/theme.py` 导出的改版前 QSS 基线
