# v3.1.0.5 (Python 版)

> 发布日期：2026-12-12
> 对应提交参考：`v3.1.0.5: UI design review rollout, empty-state guidance, first-run list fix`

本版本落地 UI 设计评审（`docs/UI_DESIGN_REVIEW.md`）的主题改进与空状态引导，
并修复首次启动时 4 个列表页引导文案不显示的 P1 缺口。QA 已完成两轮验证，
Round 2 结论 **GO（建议发布）**，详见 `docs/VERIFICATION_v3105.md`。

## UI 设计评审落地（ui/theme.py）

- 排版层级：新增 `h1` 18px/700、`h2` 15px/600、`section` 12px/700、
  `caption` 12px 次级色；全局 13px 保持不变，避免 `minimumSizeHint` 变化挤压布局
- 页签选中态：底部 2px 强调色下划线，常态预留同宽透明边框，选中不抖动
- 键盘焦点可见：输入框 / 按钮 / primary / iconBtn / ToolButton / 列表项 /
  复选框 / 单选框统一 focus 强调色，全部「只换颜色、不涨边框」，几何 Δ0
- 表格选中行降噪：高饱和蓝底白字改为浅蓝底 + 深色文字 + 左侧 2px 强调条
  （像素采样 `#2563eb` → `#eaf0ff`）
- 复选框 Qt6 稳定态：移除失效的 Qt5 qrc 对勾资源，改用强调色纯色填充，
  补齐 hover / checked:hover / disabled / focus 全套状态
- 语义色：新增 `SUCCESS/WARN/DANGER` 常量及配套 QLabel / QPushButton 选择器
  （当前无控件引用，见「已知限制」）
- 只读文本框区分：`QPlainTextEdit[readOnly="true"]` 浅底 + Consolas 等宽字体
  （像素采样 `#ffffff` → `#fbfcfe`）
- 按钮四态：primary / danger / success / iconBtn 补齐 hover / pressed /
  focus / disabled，primary 更饱满、圆角 7px、字重 700

## 空状态引导（ui/tabs.py / app/language.py）

- 对话框页编辑器 placeholder：进入或切换分类时显示
  「在此输入「{0}」的内容……」，中英文均已补齐 `dialog_empty_hint`
- 4 个列表页（运行 / 删除 / 快捷方式 / 环境设置）空状态提示行：
  「暂无条目。点击左侧「添加」按钮开始。」，中英文均已补齐 `list_empty_hint`；
  提示行 `NoItemFlags` 不可选，避免误触编辑/删除

## 本轮修复

- 修复 P1：首次启动列表页空状态引导缺失
  （`ListTabBase.__init__` 末尾补 `self.refresh_table()`，
  修正此前需打开/关闭一次配置后才显示引导的问题；本次修复后首次启动即显示）

## QA 验证摘要（Round 2 最终，结论 GO）

- `python -m pytest tests/ -q`：**43 passed + 17 subtests passed**，0 失败
- 本轮改动断言：**15/15 PASS**；对话框实例化冒烟：**16/16 PASS**
- 离屏渲染：**37 张截图**（9 页签 + 9 窗口 × 新旧主题 + 空状态），9 页切换无崩溃
- 几何回归：9 页签 `minimumSizeHint()` 8 个 Δ0，仅 `TabSfxFile` 高度 +1px；
  窗口最小高度 538 → 541（+3px），修复前后完全一致，未被撑大
- 首次启动空状态：修复后 4 个列表页 `rowCount=1`、文本正确、`flags=NoItemFlags`；
  选中提示行后编辑/删除仍禁用（`bool(entries())` 守卫生效）；空→填→清空数据流 4/4 稳定
- 中英文 `app_title` 版本号均核对为 **v3.1.0.5**

## 已知限制（不阻塞发布，列入 v3.1.0.6）

- 主题层新增的 `h2` / `caption` / `success` / `warn` / `danger` objectName 选择器
  当前无控件引用；SFX 页说明文字仍走内联样式
- `ui/tabs.py` 的 `_desc_label` 仍用内联 `setStyleSheet` 写死颜色/字号，覆盖主题；
  后续统一改为 `setObjectName("caption")`，把颜色/字号交还主题管理
