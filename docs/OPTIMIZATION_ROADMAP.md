# 7z SFX Builder Python 版 —— 优化 / 强化 / 美化方向分析

- 日期：2026-12-10
- 作者：许清楚（软件产品经理）
- 性质：**只读代码分析**，本次未修改任何代码；QA（严过关）正在验证第一版，标 P0 的缺陷请以其回归结果为准。
- 阅读范围：`app/*.py`（6 个模块）、`main.py`、`ui/main_window.py`、`ui/tabs.py`、`ui/theme.py`、`ui/widgets.py`、`ui/icons.py`、`ui/dialogs/*.py`（7 个对话框）、`tests/test_core.py`，并核对 `app/language.py` 全部 TR 键（133 个引用键均有 zh/en 定义，无缺失）。

> 优先级口径：**P0 立即**（缺陷/高风险，QA 完成后优先处理）｜**P1 下版**（体验与健壮性增强）｜**P2 远期**（不破坏第一版对齐的前提下扩展）。
> 难度口径：极易（≤10 行/单文件）｜低（≤1 人日）｜中（1~3 人日）｜高（>3 人日或需跨模块回归）。

---

## 一、优化（性能 / 稳定性 / 代码质量 / 错误处理 / 并发 / 资源释放）

| 编号 | 现状依据（文件:行） | 改进内容 | 用户价值 | 优先级 | 难度 | 风险 |
|---|---|---|---|---|---|---|
| O1 | `app/sfx_maker.py:30-31` `MakeSFXError` 未定义 `.message`；`ui/dialogs/misc_dialogs.py:64`、`ui/tabs.py:300` 却读 `exc.message`。本机实测 `MakeSFXError("x").message` 抛 `AttributeError` | 在异常类 `__init__` 中保存 `self.message = args[0]`，或统一改用 `str(exc)` | 构建失败、TEST.SFX 缺失时不再二次崩溃；当前 `BuildWorker.run` 在 except 块内访问它，会导致 QThread 异常退出、进度框无法关闭 | **P0** | 极易 | 错误键映射（`ERROR_TEXT`）依赖该值，需 QA 回归各错误路径 |
| O2 | `ui/dialogs/misc_dialogs.py:9-12` 导入清单无 `QDialogButtonBox`，但 `:161` 使用 `QDialogButtonBox(QDialogButtonBox.Close)` | 补 1 行导入 | 修复「帮助 → 关于」对话框打开即 NameError | **P0** | 极易 | 极低；若 QA 已记录该崩溃，修后需复测该入口 |
| O3 | `app/win_resources.py:22-36` 仅为 Begin/End/Update/EnumResourceNames 声明原型；`:63/:80/:293` 的 `LoadLibraryExW`、`:69/:91/:322` 的 `FreeLibrary`、`:299-313` 的 Find/Size/Load/LockResource 均未设 `restype`，64 位下指针按 c_int 截断；`:44-49` `_res_name_to_py(ptr)` 对回调参数做 `int(ptr)`，而回调签名 `:60-62/:77-79` 声明 `LPCWSTR`（会被转成 str） | 为全部 Win32 API 显式声明 argtypes/restype（`HMODULE`/`HRSRC`/`HGLOBAL`/`LPVOID` 用 `wintypes.HANDLE`/`c_void_p`）；统一 INTRESOURCE 判定，按回调实际类型分支处理 | 换图标、写版本信息不再静默失败（当前异常被 `sfx_maker.py:147-164` 吞掉仅记 warn，用户拿到无图标/无版本信息的 exe） | **P0** | 中 | 高：Win32 资源 API 误用可导致进程崩溃；必须以 QA 的 `test_update_icon_and_versioninfo`（`tests/test_core.py:372-400`）和真实 SFX 产物回归 |
| O4 | `app/sfx_maker.py:121-124` 7z 只以产物文件是否存在判断成功；`:169-171` UPX 无论 returncode 都报 `upx_ok`；两个 `subprocess.run` 均无 timeout、未收集 stderr | 检查 `returncode`，超时设置上限，失败时把 stderr 摘要随 `report` 返回；UPX 失败不得报成功 | 压缩失败能被及时发现，不再产出"看起来成功"的 exe | P1 | 低 | 可能让原本容忍失败的流程变严格，需与 QA 确认预期行为 |
| O5 | `app/sfx_maker.py:213-219` `run_test` 每次创建 `tempfile.mkdtemp`，写入 test.txt 后只返回 PID，无清理 | 进程退出后清理临时目录（可 QTimer 延迟或用进程句柄等待），或统一纳入应用临时目录 | 多次测试对话框不在系统临时目录堆积垃圾 | P1 | 低 | 过早删除会让 TEST.SFX 读不到配置，须等进程结束 |
| O6 | `app/settings.py:49-51` `save()` 直接覆盖写；`:104-153` MRU/预置/GuiFlags 每次修改都全量 `save()` | 临时文件写入 + `os.replace` 原子替换；批量操作合并为一次 save；可选保留一份 `.bak` | 崩溃/断电不会毁掉 Settings.ini（含用户 MRU、预置、档案） | P1 | 中 | 需考虑只读目录、多实例同时运行的场景 |
| O7 | `ui/main_window.py:229-239` 任一控件 `changed` 都同步执行 `collect_all()` + `build_config()` + 覆盖 `TabOutput` 文本；`ui/tabs.py:537-538` 每次 `setPlainText` 重置输出页滚动/选择 | 对刷新做 100~200ms debounce（QTimer），并保留输出页滚动位置 | 大配置/多条目编辑时输入更跟手，输出页不会被逐键重绘 | P1 | 中 | 输出页延迟更新可能被误认为不同步，需状态提示配合 |
| O8 | `app/config_builder.py:159-161` `_esc` 未被调用；`app/config_loader.py:180` `in_sfx_block` 未使用；`app/win_resources.py:206` `header` 未用、`:220-223` 重复构造 block、`:150-153` 空循环 | 清理死代码与重复计算；`ui/main_window.py:27`、`ui/tabs.py:12-16` 的未使用导入一并清理 | 降低后续维护误读风险 | P2 | 极易 | 极低；涉及 QA 测试中的模块，建议 QA 完成后处理 |

---

## 二、强化（功能增强；不得破坏第一版功能对齐）

| 编号 | 现状依据（文件:行） | 改进内容 | 用户价值 | 优先级 | 难度 | 风险 |
|---|---|---|---|---|---|---|
| S1 | `app/settings.py:69/:88` 与 `ui/dialogs/options_dialog.py:50/:80` 读写 `7z_path`，但 `app/sfx_maker.py:189-194` `_get_7zip()` 硬编码 `app_dir/3rdParty/7z.exe`；`auto_select_module` 仅出现在 `settings.py:64/:83` 和 `options_dialog.py:21`，无消费方 | 让"自定义 7z 路径"和"自动选择模块"真正生效；保留默认路径/默认模块作为回退，默认行为与现版一致 | 程序选项不再"点了没用"，符合原版语义 | P1 | 中 | 触及构建路径选择，需 QA 全量回归默认路径场景 |
| S2 | `ui/dialogs/preset_dialog.py:16-22` PRESET_MAP 仅 9 字段，`app/settings.py:10-12` PRESET_FIELDS 有 10 字段（含 HelpText），`preset_dialog.py:65-69` 保存时 HelpText 丢失；`settings.py:114-153` 仅 ini 存储 | 补齐 HelpText 映射；预置/GuiFlags 档案支持 JSON 导入导出 | 预置完整保存、可跨机器迁移 | P1 / P2（导入导出为 P2） | 低 / 中 | 低；注意与旧版 Settings.ini 双向兼容 |
| S3 | `ui/main_window.py:480-484` 打开预置管理器前未 `collect_all()`，`preset_dialog.py:65-69` 直接读 project，导致当前页面刚编辑的内容进不了新预置；`:484` `apply_all()` 在 `main_window.py:226` 把 `dirty` 清零 | 打开预置管理器前先 collect；应用预置后重新置 `dirty=True` | 避免"应用预置后关闭不提示保存"的数据丢失，新增预置包含完整当前状态 | **P0（小缺陷）** | 低 | 改变保存提示时机，需 QA 回归关闭/保存流程 |
| S4 | `app/config_builder.py:327-330` `detect_cfg_valid` 仅做头尾子串检查；`app/config_loader.py:183-191` 未知行静默忽略 | 增加轻量诊断：重复键、未知 Key、头尾顺序错误、数值越界，以警告而非拒绝打开 | 用户能发现配置笔误，同时不拒绝原版可接受文件 | P1 | 中 | 过严会破坏"与原版高度一致"，必须只警告不阻断 |
| S5 | `ui/main_window.py:497-500` 仅保存 `IntegrateContextMenu`，注释明确注册表实现留待后续 | 实现右键菜单集成 + 卸载开关（写入/删除 HKCU 项） | 补齐程序选项最后一项功能 | P2 | 中 | 需权限处理与可回滚卸载，先在独立环境验证 |
| S6 | `app/language.py:120` 已有 `msfx_run` 文案，但 `ui/dialogs/misc_dialogs.py:87-92` 构建成功只提供"打开文件位置" | 增加"运行自解压文件"按钮（带二次确认） | 构建后可立即验证产物 | P1 | 低 | 执行外部 exe 需明确提示，避免误触 |

---

## 三、美化（对齐 `ui/theme.py` 的现代风格）

| 编号 | 现状依据（文件:行） | 改进内容 | 用户价值 | 优先级 | 难度 | 风险 |
|---|---|---|---|---|---|---|
| B1 | `ui/theme.py:61-95` 定义了 QPushButton/primary/iconBtn 样式，但全文件无 `QDialogButtonBox` 规则；`misc_dialogs.py:161`、`options_dialog.py:72`、`preset_dialog.py:48` 等按钮排布各异 | 在 QSS 中统一 `QDialogButtonBox` 及按钮最小宽度/间距；各对话框主按钮统一 `setObjectName("primary")` | 二级对话框与主体风格一致，主次操作清晰 | P1 | 低 | 低；纯样式 |
| B2 | `ui/tabs.py:340-346` 表格未启用 `setAlternatingRowColors(True)`，`ui/theme.py:175-181` 已定义 `alternate-background-color` 但未生效；快捷方式页 10 列（`:478-481`）无横向 stretch | 启用交替行底色；为主要列设置 `ResizeMode.Stretch`，保留首列固定宽度 | 长列表可读性提升，宽屏下 10 列不挤 | P1 | 极低 | 低；仅视觉 |
| B3 | `ui/tabs.py:255-259` 对话框页左侧 QListWidget 未设置 `objectName="sidebar"`，`ui/theme.py:280-295` 的 sidebar 样式闲置 | 给列表设置 objectName，即可复用圆角/悬停/选中态 | 对话框页从"朴素列表"升级为现代侧栏 | P1 | 极低 | 极低 |
| B4 | `ui/main_window.py:184-200` 状态栏仅一段文本 + 两个图标按钮 | 保存/构建后复用 `_set_status` 显示耗时与产物大小（如 `msfx_done` 已含路径），未打开文件时保持"就绪" | 操作结果反馈更明确 | P1 | 低 | 低；文案需中英双语同步（`app/language.py`） |
| B5 | `main.py:24-32` 未设置高 DPI 属性/字体策略；`ui/theme.py:12-17` 固定 13px 字体 | 显式启用高 DPI 缩放，按字体度量设定最小窗口尺寸；小屏下表格可横向滚动而非压缩 | 4K 屏不糊、1366×768 下不挤 | P2 | 中 | 需多分辨率回归 |

---

## 四、可立即安全实施的小改动（QA 完成后即可执行）

以下每项 **不触碰核心构建引擎（`app/sfx_maker.py`、`app/win_resources.py`、`app/config_builder.py`、`app/config_loader.py`）**，且 ≤30 行/项；仅 O2 与 S3 涉及已观测缺陷的修复，若 QA 已复现需先验后改。

| # | 文件:行 | 行数 | 改动 | 为什么安全 | 备注 |
|---|---|---|---|---|---|
| 1 | `ui/dialogs/misc_dialogs.py:9-12` | 1 | 导入清单补 `QDialogButtonBox` | 仅补缺失导入；不改任何构建/数据行为 | 修复「关于」对话框 NameError；QA 若已测到崩溃，修后复测该入口 |
| 2 | `ui/main_window.py:27` | 1 | 删除未使用的 `ListButtons` 导入（保留 widgets 统一出口的注释可一并移除） | 纯导入清理；`ui/tabs.py:25` 已独立导入 PathInput/ListButtons/card | 不影响 QA 功能路径 |
| 3 | `ui/tabs.py:12-16` | 1 | 清理未使用的 `QButtonGroup`、`QInputDialog` 导入 | 纯导入清理 | 同上 |
| 4 | `app/language.py:126` | 1 | 中文 `msfx_cfg_missing` 错别字「找不至配置文件」→「找不到配置文件」 | 仅文案修正，en 分支不变 | TR 键不变，无逻辑影响 |
| 5 | `ui/tabs.py:341` 附近 | 1 | 表格加 `self.table.setAlternatingRowColors(True)` | 仅视觉，与 `theme.py:175-181` 已定义样式呼应 | 4 个列表页统一受益 |
| 6 | `ui/tabs.py:255` 附近 | 1 | 对话框页列表加 `self.list.setObjectName("sidebar")` | 仅视觉，激活 `theme.py:280-295` 现有样式 | 不改选中项语义 |
| 7 | `ui/dialogs/sfx_options_dialog.py:26` / `ui/dialogs/version_dialog.py:31` | 2 | 分别补 `setMinimumHeight(...)`，避免小屏下控件重叠 | 仅尺寸约束 | 可选，按 QA 截图决定 |

> 不建议放进"立即安全"清单的两项（虽为 P0，但必须 QA 回归）：O1 `MakeSFXError.message` 修复（涉及错误路径与构建线程）、O3 Win32 资源句柄修复（涉及核心资源模块，崩溃风险高）。S3 预置 dirty 语义修复也建议随 QA 回归一起做。

---

## 五、给团队的顺序建议

1. QA 完成当前验证后，先处理 O1 / O2 / O3 三项 P0 缺陷，再执行上表 7 项小改动。
2. 下版以 S1（程序选项真正生效）、S3（预置 dirty 语义）、S6（一键运行）为主，UI 同步做 B1~B4；全程保持"第一版功能对齐"边界不变。
3. 远期再考虑 S5 右键菜单、B5 高 DPI，以及 JSON 导入导出；所有新增能力默认关闭或保持原版行为，避免改变老用户习惯。
