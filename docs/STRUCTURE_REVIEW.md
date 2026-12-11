# 7z SFX Builder Py 版 代码结构化审查报告

- 版本：v1.0
- 日期：2026-12-10
- 作者：高见远（软件架构师）
- 性质：**只读审查，未修改任何代码**
- 审查基准：`docs/ARCHITECTURE.md`（设计基准）、`docs/PRD.md` v0.2（P0 功能基准）
- 审查对象：`main.py`、`app/*.py`（7 模块）、`ui/tabs.py`、`ui/main_window.py`、`ui/dialogs/*.py`（8 模块）、`ui/widgets.py`（共约 4576 行）
- 快照说明：审查期间工程师正在并行修复 Bug，本报告以 **22:56~23:00 的磁盘快照**为准。已按约定排除两个已知修复项（`MakeSFXError.message`：当前 `app/sfx_maker.py:30-35` 已修；7z listfile 参数：当前 `app/sfx_maker.py:124`，不重复报告）。

---

## 0. 结论摘要

| 严重度 | 数量 | 说明 |
|---|---|---|
| **P0 必须修** | **3** | 2 个对话框必崩（已用 offscreen 实例化复现）+ 1 个 P0 功能入口缺失 |
| P1 建议修 | 10 | 设置项不生效、异常吞掉、隐式反向依赖等 |
| P2 可选 | 10 | 死代码、导入分层、文案键清理、线程意图显式化等 |

模块划分整体符合设计：**app/ 完全不依赖 PySide6（已验证：app 内仅 language.py:167/337 的关于文案字符串出现 "PySide6" 字样，无 import），ui/ 单向依赖 app/，无循环依赖**。核心风险集中在对话框层的两处低级错误、SFXProject 数据入口缺口与线程/错误的工程化细节。

---

## 1. 模块职责与依赖方向

| # | 发现 | 证据（文件:行） | 严重度 | 改进建议 |
|---|---|---|---|---|
| 1.1 | app/ 引擎纯净性达标：`config_builder/config_loader/settings/sfx_maker/win_resources/language` 均不 import PySide6；ui→app 单向；模块级无环。`ui.dialogs` 惰性导入只出现在 tabs 方法体内（`ui/tabs.py:155,459,475,495,511,629,641`），不构成环 | `app/*.py` 全文；`ui/tabs.py:18-25`；`ui/dialogs/__init__.py:2-8` | 无（合规） | 保持现状；在 CI 加一条 `grep PySide6 app/` 断言防回归 |
| 1.2 | `detect_cfg_valid` 定义在 `app/config_builder.py:345`，UI 却从 `app/config_loader` 间接导入——依赖的是 loader 的临时再导出（`app/config_loader.py:12`），owner 变更即断 | `ui/main_window.py:15`、`:314`；`app/config_loader.py:12` | P2 | 改为 `from app.config_builder import CFG_HEADER, SFXProject, build_config, detect_cfg_valid`（1 行，可立即实施） |
| 1.3 | Tab 通过 `self.window_ref` 和 `self.window()` 反向读取 MainWindow 的 `project/app_dir/settings`，形成运行时环；与设计 §3.1 的「Tab 只接收 project 参数」不一致，Tab 脱离主窗口即不可用 | `ui/main_window.py:79`；`ui/tabs.py:249`、`:294-301`、`:157-158`、`:654-657` | P1 | 构造函数注入 `app_dir`、`settings`（或回调 `on_test(config_text)->None`），删除 `window_ref`；约 20 行 |
| 1.4 | 列表页 `entries()` 读构造时缓存的 `self._project`（`BaseTab.__init__`），而非 `collect/apply` 传入的 project；当前因 `_reset_project` 采用 `__dict__.update` 原地改对象（`ui/main_window.py:240-243`）才没出错，一旦未来改为替换对象即全表失效 | `ui/tabs.py:35`、`:452`、`:469`、`:488`、`:505`；`ui/main_window.py:242` | P1 | `entries()` 增加 `project` 参数或让 `apply()` 重置 `self._project = p`（4 行，可立即实施） |
| 1.5 | `TabDialogs` 直接 import `app.sfx_maker.run_test`（`ui/tabs.py:22`）而非由 MainWindow 统一调度测试，UI 层承担了进程启动职责 | `ui/tabs.py:22`、`:292-303`；`ui/main_window.py:476-477` | P2 | 把测试调度上移到 MainWindow，`TabDialogs` 只发 `test_requested` 信号（约 10 行） |

---

## 2. SFXProject 单一数据源一致性

逐字段核对 `app/config_builder.py:93-156` 的全部 **57 个 dataclass 字段**在 UI 层的引用（AST 抽取 + 正则全量扫描）：

- **56 个字段可在 UI 找到 collect/apply 或对话框写入路径**；主菜单页 16/16、标题文本 8/8、对话框 6/6、列表 4/4、自解压页其余字段均有对应控件。
- **唯一无 UI 写入入口的字段：`files_to_archive`**（`app/config_builder.py:151`）。UI 层仅在主窗口构建前读取/清空（`ui/main_window.py:435`、`:438`、`:446`），TabSfxFile 没有任何「添加待打包文件/目录」控件（`ui/tabs.py:549-692`）。因此**新建工程无法触发 7z 打包分支**（`app/sfx_maker.py:94-104` 的 `arc_type=2` 永不可达），只能编辑已有 7z 包。→ **P0**，见 §7 P0-3。

| # | 发现 | 证据（文件:行） | 严重度 | 改进建议 |
|---|---|---|---|---|
| 2.1 | `files_to_archive` 无写入入口，P0-13「7z 打包」功能不可达 | `app/config_builder.py:151`；`ui/tabs.py:568-609`；`app/sfx_maker.py:94-104` | **P0** | TabSfxFile 增加 QListWidget + 添加文件/目录/移除按钮，直接写 `self._project.files_to_archive`，变更发 changed；保存时由 `build_config` 的 `7zSFXBuilder_SFXFile_N` 行持久化 |
| 2.2 | `collect()` 内做状态突变：`if p.sfx_module: p.use_default_module = False`。采集函数应只搬运控件状态，不能改语义字段；且无 UI 可恢复 True，开关被用户输入永久覆盖 | `ui/tabs.py:675-676` | P1 | 增加显式「使用默认模块」复选框并只由它写 `use_default_module`，从 collect 中删除该判断（3 行，可立即实施） |
| 2.3 | `TabDialogs` 用 `_texts` 字典缓存 6 个对话框文本，`project` 与缓存双写；目前靠「所有读取前必调 collect_all()」维持一致（如 `ui/tabs.py:296`、`ui/main_window.py:337/427/534`），任一新增读路径都可能读到旧值 | `ui/tabs.py:250`、`:276-279`、`:305-319` | P1 | 让 QPlainTextEdit 的 textChanged 直接写 `self._project.<field>`（已有 project 引用），去掉 `_texts` 缓存；约 15 行 |
| 2.4 | `config_builder.py` 生成 `OverwriteMode="1+8"/"2+8"`（`app/config_builder.py:266-272`），loader 用 `"8" in value` + `startswith` 解析（`app/config_loader.py:246-253`），往返一致；无重复缓存问题 | 同上 | 无（合规） | 保持 |

---

## 3. 错误处理策略

用 AST 扫描全仓库 `TR("字面量")` 调用并与 `LANG["zh"]/LANG["en"]` 键集合比对：**无字面量键缺失**；动态键（标签页/日志/列标题）经逐项核对，`STEP_TEXT`（`ui/dialogs/misc_dialogs.py:19-28`）与 `ERROR_TEXT`（`:31-37`）的所有值均在两种语言存在；`TR.__call__` 有 en→zh→key 三级回退（`app/language.py:374-378`）。

| # | 发现 | 证据（文件:行） | 严重度 | 改进建议 |
|---|---|---|---|---|
| 3.1 | 7z/UPX 子进程忽略返回码，`subprocess.run` 结果 `r` 赋值后从未使用；7z 失败仅靠「输出文件是否存在」判断，UPX 即使非零退出也报 `upx_ok` | `app/sfx_maker.py:125`、`:173-175` | P1 | 检查 `r.returncode`，非 0 时 `report(..., 2, stderr[:200])` 或抛 `MakeSFXError`（约 8 行） |
| 3.2 | 图标替换、版本写入的 `except Exception` 完全吞掉异常对象，只报固定 `icon_fail/version_fail`，用户与日志都无法定位原因 | `app/sfx_maker.py:148-153`、`:163-168` | P1 | `except Exception as exc: self.report("icon_fail", 2, f"{type(exc).__name__}: {exc}")`（约 4 行） |
| 3.3 | `BuildWorker.run` 兜底 `except Exception` 把原始异常文本当「错误键」发射，`on_fail` 再 `TR(err_key)`——非本地化且可能泄露内部路径 | `ui/dialogs/misc_dialogs.py:65-66`、`:126-129` | P2 | 改为 `self.fail.emit("msfx_fail")`，同时 `logging.exception(...)`（2 行，可立即实施） |
| 3.4 | 文件 IO 的 OSError 直接 `str(exc)` 弹窗，绕过 TR，英文界面出现中文/系统路径 | `ui/main_window.py:311-312`、`:342-343`；`ui/tabs.py:302-303` | P2 | 统一调用 `self.show_error("io_error", str(exc))` 并新增 TR 键（3 行，可立即实施） |
| 3.5 | `Settings.__init__` 对 `configparser.Error`/解码失败静默 pass，损坏的 Settings.ini 会被当作空配置覆盖写回，用户历史设置丢失且无提示 | `app/settings.py:21-31`、`:49-51` | P1 | 解析失败时保留 `.bak` 副本并在状态栏提示；至少不要静默覆盖 |
| 3.6 | `MakeSFXError.message` 已修复为错误键属性（`app/sfx_maker.py:30-35`）；`TabDialogs.on_test` 与 `show_error` 的映射链完整 | `ui/tabs.py:300-301`；`ui/main_window.py:256-258` | 无（合规） | 保持 |

---

## 4. 线程安全

| # | 发现 | 证据（文件:行） | 严重度 | 改进建议 |
|---|---|---|---|---|
| 4.1 | `BuildWorker` 持有 `copy.deepcopy(project)`，构建期间主窗口仍可编辑 project（`ui/main_window.py:464-469` 仅禁用工具栏、未禁用 Tab 与菜单），因深拷贝快照完整（含 4 个 entries 列表与 VersionInfo），无数据竞争 | `ui/dialogs/misc_dialogs.py:50-53`；`ui/main_window.py:427-467` | 无（合规） | 保持深拷贝；建议构建期间同时禁用中央 TabWidget 与文件菜单 |
| 4.2 | worker 不触碰 QWidget：`run()` 只调用 `SFXBuilder.build()` 并发信号；`report` 回调仅 `log.emit`（线程安全） | `ui/dialogs/misc_dialogs.py:55-66` | 无（合规） | 保持 |
| 4.3 | 信号槽用默认 `AutoConnection`；因发射线程与接收对象线程不同，Qt 自动排队，实际安全，但设计文档 §3.1 约定的是显式信号契约，代码未表达意图 | `ui/dialogs/misc_dialogs.py:100-103` | P2 | 显式 `Qt.QueuedConnection`（4 行，可立即实施）；另设计文档的 `log` 为 2 参，实现为 3 参 `(key, kind, extra)`，更新文档以消除漂移 |
| 4.4 | 进度对话框只覆写 `reject()` 阻止线程运行中关闭（`ui/dialogs/misc_dialogs.py:138-142`），未覆写 `closeEvent`；窗口标题栏 X 的行为依赖 QDialog 默认实现；worker 以 dialog 为 parent（`:99`），若强行销毁存在 QThread 析构竞态 | 同上 | P2 | 覆写 `closeEvent` 调用 `if self.worker.isRunning(): event.ignore() else: super().closeEvent(event)`（4 行，可立即实施）；worker 结束再 `wait()` |
| 4.5 | `run_test()` 用 `Popen` 非阻塞返回 PID，未清理临时目录，多次测试累积 `%TEMP%\7zSFXBuilderTest_*` | `app/sfx_maker.py:217-223` | P2 | 测试进程结束后清理；或复用固定临时目录 |

---

## 5. 死代码与重复代码（均经 Grep 引用统计确认）

| # | 符号/逻辑 | 引用统计（全仓库） | 严重度 | 改进建议 |
|---|---|---|---|---|
| 5.1 | `_esc()` | 仅定义 1 处：`app/config_builder.py:159` | P2 | 删除（与 `format_path_data` 重复且语义不同，易误用） |
| 5.2 | `load_config_file()` | 仅定义：`app/config_loader.py:369`；UI 未调用 | P2 | 要么在主窗口打开流程改用它（获得 GBK 兼容 + 统一校验），要么删除。建议前者，替换 `_read_config_text` 的纯二进制扫描 |
| 5.3 | `Settings.apply_7zip_options()` | 仅定义：`app/settings.py:161` | P2 | 删除，或让 `MainWindow._apply_startup_defaults`（`ui/main_window.py:57-67`）改调它，消除 4 行重复赋值 |
| 5.4 | 未使用导入/变量 | `app/settings.py:6` `sys`、`:8` `VersionInfo`；`app/sfx_maker.py:13` `format_path_data`、`:125` `r`；`ui/tabs.py:24` `TEXT_SUB`、`:25` `card`；`ui/dialogs/misc_dialogs.py:16` `TEXT_SUB`；`ui/widgets.py:10` `ACCENT` | P2 | 批量删除（每处 1 行，可立即实施） |
| 5.5 | `PathInput` 的 `extra_buttons`（含 `btn_key`/`btn_info` 分支）与 `show_info` 参数 | 定义于 `ui/widgets.py:18-39`，无任何调用方传入 | P2 | 保留 `info_callback`  usefulness 或整体删除该分支（约 12 行） |
| 5.6 | 未使用静态工厂：`OptionsDialog.get_options`、`PresetManagerDialog.open_manager` | 定义于 `ui/dialogs/options_dialog.py:97-101`、`ui/dialogs/preset_dialog.py:112-116`，主窗口直接构造（`ui/main_window.py:480`、`:489`） | P2 | 二选一：主窗口改用工厂，或删除工厂，恢复 §3.3 约定一致性（约 6 行） |
| 5.7 | `win_resources` 死代码：`_int_res`（逻辑亦冗余：两个 or 分支相同）、`update_icon` 中「for…pass」空循环、`_string_block` 中 `sub_hdr`/`block` 被重新赋值前从未使用、`extract_icon` 无调用方 | `app/win_resources.py:51-53`、`:164-166`、`:232-236`、`:300-323` | P2 | 删除前三处；`extract_icon` 如属未来「模块信息」用途可保留并加注释（约 15 行） |
| 5.8 | 未使用 TR 键（zh/en 双份）：`btn_delall`、`msfx_run`、`msg_cfg_too_big`、`msg_saved_ok`、`sfxopt_solid` | `app/language.py:48/231`、`:120/294`、`:148/320`、`:193/360`、`:172/341` | P2 | 删除或补实现（如 `msg_saved_ok` 与 `msg_saved` 完全重复，删前者，约 5 行） |
| 5.9 | 重复逻辑：`build_config` 9 个行桶按原版顺序拼接，结构良好；无值得合并的重复 | `app/config_builder.py:200-209`、`:335-342` | 无（合规） | 保持（注释已标明 au3 行号，维护成本低） |
| 5.10 | 未使用常量/键：`STEP_COUNT=7` 使用正常；`ListButtons.actions` 元组未被引用 | `ui/widgets.py:66` | P2 | 删除该属性或用于 `set_enabled` 的键校验（1 行） |

---

## 6. 目录组织与可维护性

| # | 发现 | 证据（文件:行/行数） | 严重度 | 改进建议 |
|---|---|---|---|---|
| 6.1 | 文件规模：`ui/tabs.py` 692 行（9 页同文件）、`ui/main_window.py` 550 行、`app/config_loader.py` 391 行、`app/win_resources.py` 335 行；均在可维护范围但 tabs 已接近上限 | `wc -l` 统计（见 §0 快照） | P2 | 若后续加文件列表页使 tabs.py >1000 行，按设计文档允许拆为 `ui/tabs/` 包（每页一文件），类名与接口不变；当前不必拆 |
| 6.2 | 命名一致性总体良好：`TabXxx`/`XxxDialog`/`collect`/`apply`/`changed` 与设计一致；但对话框返回值命名三种并存（`.entry`/`.data`/`.options`），调用方需记忆 | `ui/tabs.py:459-512`、`:631-647`；`ui/dialogs/*.py` | P2 | 在 `ui/dialogs/__init__.py` 顶部补一段约定注释即可，不改接口 |
| 6.3 | 单职责问题：`MainWindow` 承担菜单/工具栏/MRU/拖拽/文件 IO/构建调度/设置 7 类职责（550 行）；`main.py` 仅 38 行健康 | `ui/main_window.py:32-550`；`main.py:1-38` | P2 | 可抽出 `FileController`（打开/保存/MRU）与 `BuildController`（构建/进度），非本版本必须 |
| 6.4 | 设计文档 §2.1 预估 `ui/tabs.py` ~900 行，实际 692 行（更紧凑）；`ui/dialogs` 实际拆为 8 文件（设计建议 11 文件，合并合理），无设计漂移 | `docs/ARCHITECTURE.md` §2.1 与实际文件列表 | 无（合规） | 更新设计文档的文件清单为实际形态，避免后续审查误判 |

---

## 7. PRD P0 功能实现入口对照表

| P0 条目 | 实现位置（文件:行/函数） | 完整性 |
|---|---|---|
| P0-1 主框架菜单/工具栏/9 标签页 | `ui/main_window.py:89-208`；`ui/tabs.py:60-692` | ✅ 完整 |
| P0-2 状态栏 + 右下两按钮 | `ui/main_window.py:183-199`；`ui/tabs.py:515-546` | ✅ 完整 |
| P0-3 配置生成（全指令） | `app/config_builder.py:198-342 build_config`；`ui/main_window.py:235-238` | ✅ 完整 |
| P0-4 配置解析回填 | `app/config_loader.py:180-366 parse_config`；`ui/main_window.py:306-322` | ✅ 完整 |
| P0-5 主菜单页 | `ui/tabs.py:60-195 TabMain` | ✅ 完整 |
| P0-6 标题\文本页 | `ui/tabs.py:198-236 TabTitleText` | ✅ 完整 |
| P0-7 对话框页 + 测试 | `ui/tabs.py:239-319`；`app/sfx_maker.py:201-223 run_test` | ✅ 完整 |
| P0-8 运行页 | `ui/tabs.py:445-461`；`ui/dialogs/entry_dialogs.py:33-133` | ✅ 完整 |
| P0-9 删除页 | `ui/tabs.py:463-476`；`ui/dialogs/entry_dialogs.py:136-186` | ✅ 完整 |
| P0-10 快捷方式页 | `ui/tabs.py:479-496`；`ui/dialogs/entry_dialogs.py:189-280` | ✅ 完整 |
| P0-11 环境设置页 | `ui/tabs.py:499-512`；`ui/dialogs/entry_dialogs.py:283-312` | ✅ 完整 |
| P0-12 自解压文件页 | `ui/tabs.py:549-692 TabSfxFile` | ⚠️ 部分：`files_to_archive` 无 UI（见 P0-3） |
| P0-13 SFX 构建引擎 + 进度 | `app/sfx_maker.py:52-198`；`ui/dialogs/misc_dialogs.py:43-143`；`ui/main_window.py:426-471` | ⚠️ 部分：打包分支 UI 不可达；7z 路径设置无效（P1） |
| P0-14 换图标/版本信息 | `app/win_resources.py:149-201,278-297`；`ui/dialogs/version_dialog.py:26-54` | ✅ 完整（图标/版本失败仅记日志，见 3.2） |
| P0-15 打开/保存/另存/关闭/重新打开 | `ui/main_window.py:263-405` | ✅ 完整 |
| P0-16 MRU | `ui/main_window.py:383-405`；`app/settings.py:95-111` | ✅ 完整 |
| P0-17 拖拽打开 | `ui/main_window.py:410-421` | ✅ 完整 |
| P0-18 程序选项 6 项 | `ui/dialogs/options_dialog.py:20-101`；`ui/main_window.py:485-500`；`app/settings.py:53-93` | ⚠️ 部分：对话框**必崩**（P0-2）；`7z_path`/`ignore_empty_vers`/`auto_select_module` 存储但不生效；右键菜单仅存设置（设计已默认降级） |
| P0-19 预置管理器 | `ui/dialogs/preset_dialog.py:25-116`；`app/settings.py:113-132` | ✅ 完整 |
| P0-20 GUIFlags/MiscFlags 档案 | `ui/dialogs/guiflags_dialog.py:57-175`；`app/settings.py:134-159` | ❌ **对话框必崩**（P0-1） |
| P0-21 Settings.ini 兼容 | `app/settings.py:15-165`（含原版 GuiFlags 单节格式与 GBK 回退） | ✅ 完整 |
| P0-22 中英双语切换 + 帮助菜单 | `main.py:26-28`；`ui/main_window.py:137-173,502-520`；`app/language.py:3-381` | ✅ 完整（按设计重启生效） |
| P0-23 第三方工具链 | `app/sfx_maker.py:55-61,193-198,211-223` | ⚠️ 部分：`7z_path` 选项未传入（P1） |

统计：完整 17 条 / 部分 4 条 / 不可用 2 条。

---

## 8. 结构化改进优先级清单

### P0（必须修，3 条）

1. **P0-1 GUIFlags 对话框必崩** — `ui/dialogs/guiflags_dialog.py:63` 把 `parse_gm()` 的 `(gm, mf)` 元组整体赋给 `gm`，`:82`/`:93` 执行 `gm & bit` 抛 `TypeError`。offscreen 实例化复现。修法：`gm, _ = parse_gm(gui_flags); _, mf = parse_gm(misc_flags)`。**≤30 行：可立即实施（实为 1 行）**
2. **P0-2 程序选项对话框必崩** — `ui/dialogs/options_dialog.py:12-15` 未导入 `QHBoxLayout`，`:65` 使用时 `NameError`。offscreen 实例化复现。修法：import 列表补 `QHBoxLayout`。**≤30 行：可立即实施（1 行）**
3. **P0-3 待打包文件无 UI 入口** — `ui/tabs.py:549-692` 无 `files_to_archive` 编辑器，导致 `app/sfx_maker.py:94-104` 的 7z 打包分支不可达。修法：TabSfxFile 增文件列表 + 添加文件/目录/移除按钮，写 project 并发 changed。约 60-80 行，**不可立即实施**。

### P1（建议修，10 条）

4. 7z.exe 路径选项无效：`app/settings.py:69,88` → `ui/dialogs/options_dialog.py:50,80` → `app/sfx_maker.py:194` 硬编码。给 `SFXBuilder` 增 `sevenzip_path` 并用 opts 传入。**≤30 行：可立即实施**
5. `ignore_empty_vers` 未生效：`app/settings.py:65` 读入后无人使用，`ui/tabs.py:645-646` 无条件按空否判断。**≤30 行：可立即实施**
6. `collect()` 副作用翻转 `use_default_module`：`ui/tabs.py:675-676`。**≤30 行：可立即实施**
7. 列表页 `_project` 缓存与传参 project 不一致：`ui/tabs.py:452/469/488/505`。**≤30 行：可立即实施**
8. Tab 反向依赖 MainWindow：`ui/main_window.py:79`、`ui/tabs.py:249,294-301,654-657`，改构造注入（约 20 行）。**≤30 行：可立即实施**
9. 子进程返回码与异常诊断：`app/sfx_maker.py:125,148-153,163-168,173-175`。
10. `Settings` 解析失败静默覆盖：`app/settings.py:21-31,49-51`。
11. `win_resources.enum_resource_names` 语言按索引配对多资源时会错配：`app/win_resources.py:70-96`。
12. `parse_run_prefix` 长前缀硬编码为 `fm999:/del0:/shc0:` 丢失原值：`app/config_loader.py:69-74`。**≤30 行：可立即实施**
13. 静态工厂与直接构造混用：`ui/dialogs/options_dialog.py:97-101`、`ui/dialogs/preset_dialog.py:112-116` 对 `ui/main_window.py:480,489`。**≤30 行：可立即实施**

### P2（可选，10 条）

14. 死代码批量清理（§5.1/5.3/5.4/5.5/5.7/5.8/5.10）：约 40 行，单次提交可完成。
15. `detect_cfg_valid` 改从 owner 模块导入：`ui/main_window.py:15`。**≤30 行：可立即实施**
16. OSError 本地化：`ui/main_window.py:312,343`、`ui/tabs.py:303`。**≤30 行：可立即实施**
17. `BuildWorker` 兜底异常改固定错误键 + logging：`ui/dialogs/misc_dialogs.py:65-66`。**≤30 行：可立即实施**
18. `BuildProgressDialog.closeEvent` + `wait()`：`ui/dialogs/misc_dialogs.py:99,138-142`。**≤30 行：可立即实施**
19. 线程信号显式 `Qt.QueuedConnection` 并同步文档 3 参签名：`ui/dialogs/misc_dialogs.py:46,100-103`。**≤30 行：可立即实施**
20. 右键菜单补上移/下移（与按钮等价，P1-5）：`ui/tabs.py:396-406`。**≤30 行：可立即实施**
21. `run_test` 临时目录回收：`app/sfx_maker.py:217-223`。**≤30 行：可立即实施**
22. `TabDialogs` 初始 `currentRow` 未选中但 `_cur=0`：`ui/tabs.py:251-261`（启动后列表无高亮），加 `setCurrentRow(0)`。**≤30 行：可立即实施**
23. 更新 `docs/ARCHITECTURE.md` §2 文件清单为实际形态（dialogs 8 文件、tabs.py 692 行）。

---

## 9. 审查方法与可复核性

- 静态：AST 解析 `SFXProject` 57 字段 + `LANG` 键集合；全仓库正则引用计数（Grep 统计，非主观判断）。
- 动态（只读）：`QT_QPA_PLATFORM=offscreen` 下实例化 `MainWindow`（9 标签页 OK）、8 个对话框——`GuiFlagsDialog` 与 `OptionsDialog` 复现异常，其余 6 个 OK。
- 未执行构建类操作，未修改任何文件，未清理任何临时文件。

---

## 10. 复核附注（审查后修复，2026-12-10）

工程师已在报告落盘后修复两处必崩项，架构师再次以 offscreen 方式复核（仅读代码、不改动源码）：

- P0-1 已关闭：`ui/dialogs/guiflags_dialog.py:63-64` 现为 `gm, _ = parse_gm(gui_flags)` / `_, mf = parse_gm(misc_flags)`，实例化正常，`encode_gm` 输出正确。
- P0-2 已关闭：`ui/dialogs/options_dialog.py:12-15` 已补 `QHBoxLayout` 与 `QPushButton`，`accept()` 正常返回 8 个键（6 个复选 + `7z_path` + `upx_commands`）。
- **当前仍有效的 P0 仅剩 P0-3**（`files_to_archive` 无 UI 入口），已由工程师上报 team-lead 决策是否纳入本批次；P1/P2 清单不变。
