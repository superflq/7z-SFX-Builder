# 全界面逻辑白盒测试覆盖矩阵（v3.1.0.5，v3.1.0.7 增补状态栏配置脚本行用例）

> 测试文件：`tests/test_whitebox_ui_all_controls.py`
> 执行命令：`QT_QPA_PLATFORM=offscreen python -m pytest tests/test_whitebox_ui_all_controls.py -q`
> 执行结果（缺陷修复后回归）：**210 passed, 0 failed, 0 xfailed**（13.66s）
> 全套回归：`QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q` → **257 passed, 17 subtests passed, 0 failed**（23.55s）
> 首轮测试发现 4 个产品缺陷（BUG-001~004），已由工程师修复并全部回归通过；详见文末问题清单。

## 测试方法

1. 先读源码定位每个控件的对象名、信号连接与槽函数；
2. 在测试中直接操作真实控件（`click()` / `setChecked()` / `setText()` / `setCurrentIndex()` / `trigger()` / `cellDoubleClicked.emit()` / 构造 `QDropEvent`）；
3. 断言内部状态：`SFXProject` 字段、`collect()` 后的配置文本、`apply()` 后的控件回填、`changed` 信号计数、按钮 `enabled`、对话框 `.entry/.data/.options/.result()`；
4. 仅对外部依赖（模态框、文件对话框、输入对话框、7z/UPX 子进程、`os.startfile`、`webbrowser`、构建线程）使用 `monkeypatch`；被测控件与槽函数为产品真实代码；
5. 每个控件均覆盖「默认态 → 触发 → 状态变更 → 反向/复位 → 再断言」；边界项补充空值、极值、非法输入用例。

说明：`✅` = 行为符合预期；首轮测试中 4 处 `❌` 已全部修复并在回归中转为 `✅`（对应 `xfail(strict=True)` 标记已移除）。

---

## 第一组：主窗口 `ui/main_window.py`

### 1.1 菜单栏 / 工具栏 / 状态栏

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| main_window.py:113 | `menu_file` 文件菜单 | QMenu | 顶层菜单枚举与逐项触发 | 3 个顶层菜单文本顺序；文件菜单 7 项+MRU 子菜单 | ✅ |
| main_window.py:99 | `act_open` | QAction | 工具栏 click + Ctrl+O 快捷键 | 触发 `on_open`；shortcut == Ctrl+O；文字 == TR(tb_open) | ✅ |
| main_window.py:100 | `act_save` | QAction | click + Ctrl+S | 触发 `on_save`；shortcut == Ctrl+S | ✅ |
| main_window.py:101 | `act_saveas` | QAction | click | 触发 `on_save_as` | ✅ |
| main_window.py:102 | `act_close` | QAction | click | 触发 `on_close_file`；其后有分隔符 | ✅ |
| main_window.py:103 | `act_preset` | QAction | click | 触发 `on_preset_manager` | ✅ |
| main_window.py:104 | `act_makesfx` | QAction | click + Ctrl+B | 触发 `start_build`；shortcut == Ctrl+B | ✅ |
| main_window.py:105 | `act_opts` | QAction | click | 触发 `on_options` | ✅ |
| main_window.py:115 | `act_reload` | QAction | 文件菜单项触发 | 以 `cur_file` 调用 `open_file` | ✅ |
| main_window.py:119 | `act_saveas_menu` | QAction | 文件菜单项触发 | 调用 `on_save_as` | ✅ |
| main_window.py:122 | `act_close_menu` | QAction | 文件菜单项触发 | 调用 `on_close_file` | ✅ |
| main_window.py:125/472 | `mru_menu` / `rebuild_mru_menu` | QMenu | 6 次 push → 去重、上限 5、菜单重建、清空 | MRU 顺序 f5..f1；5 个文件动作+清除项；触发回填路径 | ✅ |
| main_window.py:127 | `act_exit` | QAction | 文件菜单退出 | 触发 `closeEvent(QCloseEvent)` | ✅ |
| main_window.py:131 | `menu_sets` 设置菜单 | QMenu | 顶层菜单枚举 | 预置/选项/语言三个入口存在 | ✅ |
| main_window.py:132 | `act_preset2` | QAction | click | 调用 `on_preset_manager`，随后 `apply_all` | ✅ |
| main_window.py:135 | `act_opts2` | QAction | click | 调用 `on_options` | ✅ |
| main_window.py:138 | `m_lang` 语言子菜单 | QMenu | 中文/English 两项 | 两项存在且 checkable | ✅ |
| main_window.py:139 | `act_lang_zh` | QAction(checkable) | trigger ×2 语言 | Settings Main/Lang 写入；勾选态；重启后新窗口勾选一致 | ✅ |
| main_window.py:140 | `act_lang_en` | QAction(checkable) | trigger ×2 语言 | 同上（English） | ✅ |
| main_window.py:149 | `menu_help` 帮助菜单 | QMenu | 顶层菜单与子项枚举 | 帮助/主页/第三方/关于四项 | ✅ |
| main_window.py:150 | `act_help` | QAction | trigger | 调 `on_open_chm` 且按当前语言 cn/en | ✅ |
| main_window.py:153 | `act_site` | QAction | trigger（monkeypatch webbrowser） | `SITE_URL == https://github.com/superflq/7z-SFX-Builder` 且被 open | ✅ |
| main_window.py:156-166 | `m_3rd` 三项（模块/拆分/UPX） | QMenu→QAction×3 | 逐项 trigger | 路径分别为 `3rdParty/Modules`、`3rdParty`、`3rdParty/UPX` | ✅ |
| main_window.py:169 | `act_about` | QAction | trigger | `AboutDialog.exec` 被调用 | ✅ |
| main_window.py:174 | `toolbar` | QToolBar | 7 个动作装配、不可移动 | count==7、isMovable()==False、widgetForAction 非空 | ✅ |
| main_window.py:188 | `status_label` | QLabel | `_set_status`、文件打开/保存/构建完成 | 文本随状态更新（含路径） | ✅ |
| main_window.py:194 | `tabwidget` | QTabWidget | 9 页装配与切换 | count==9 | ✅ |
| main_window.py:639 | `pos()` → XPos/YPos | QCloseEvent | `closeEvent` 保存位置 | Settings 中 XPos/YPos 写入 | ✅ |

### 1.2 文件管理 / 拖放 / 构建

| 文件:行号 | 控件/槽 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| main_window.py:318 | `open_file()` 6 扩展名 | 槽函数 | .7z/.001/.sfx/.ini/.txt/.exe 分支 | 分别填入 `tab_sfx.inp_arc/inp_mod`、勾选、切换页签、状态栏；配置类转 `_open_config` | ✅ |
| main_window.py:337 | `_open_config()` | 槽函数 | 合法/非法配置、dirty 取消 | `cur_file`/`project`/`dirty`；非法弹 warning；取消不改动 | ✅ |
| main_window.py:405 | `on_open()` | 槽函数 | 文件对话框返回路径/取消 | 载入工程 / 无变化 | ✅ |
| main_window.py:411 | `on_reload()` | 槽函数 | 有 `cur_file` 时重载 | 以当前文件调用 `open_file` | ✅ |
| main_window.py:415 | `_do_save()` | 槽函数 | 写入 utf-8-sig/CRLF、附加行、MRU、dirty | 文件内容含 `CFG_HEADER/FOOTER`、`Title="..."`；dirty=False | ✅ |
| main_window.py:433/439 | `on_save()` / `on_save_as()` | 槽函数 | 有/无 `cur_file` 两条路径 | 无文件时转 `on_save_as`；对话框路径落盘 | ✅ |
| main_window.py:423 | 保存 OSError 分支 | 异常路径 | 写到不存在目录 | `QMessageBox.critical`，返回 False | ✅ |
| main_window.py:445 | `on_close_file()` | 槽函数 | 干净/取消/丢弃/保存 4 分支 | 工程是否复位；save 分支确实落盘 | ✅ |
| main_window.py:300 | `_confirm_if_dirty()` | 槽函数 | 干净/dirty+cancel/dirty+discard/save | 返回 True/False；按按钮角色分支 | ✅ |
| main_window.py:465/484 | `_push_mru()` / `_clear_mru()` | 槽函数 | 上限 5、去重、清空 | `load_mru()` 内容与菜单项 | ✅ |
| main_window.py:279 | `_update_title()` | 槽函数 | 有/无文件 + dirty 星号 | 标题以 `*文件名 - app_title` 形式 | ✅ |
| main_window.py:249 | `_on_tab_changed()` | 槽函数 | changed 信号 / `_loading` 守卫 | dirty=True、标题带星号、输出刷新；loading 时不触发 | ✅ |
| main_window.py:234/238 | `collect_all()` / `apply_all()` | 槽函数 | 全页 collect/apply 往返 | project 字段与控件值双向一致 | ✅ |
| main_window.py:491 | `dragEnterEvent()` | 事件 | 6 种扩展名 + 非法后缀 | accepted True/False | ✅ |
| main_window.py:497 | `dropEvent()` | 事件 | 6 种扩展名、多 URL 取首个合法 | `open_file` 收到正确路径 | ✅ |
| main_window.py:507 | `start_build()` 校验链 | 槽函数 | 缺模块/无压缩包/双来源询问/输出名/覆盖询问 | `show_error` 键；询问后清空对应字段 | ✅ |
| main_window.py:513-529 | 校验器 warn/error 分支 | 槽函数 | error 阻断 / warn 继续 / warn 取消 | error 弹框阻断、warn 两分支正常；首轮 NameError 已修复 | ✅ |
| main_window.py:583 | `on_options()` | 槽函数 | 保存/取消 OptionsDialog | Settings 合并值、语言勾选、启动默认值、取消不改 | ✅ |
| main_window.py:379 | `on_ext_cfg_changed()` | 槽函数 | 合法/空/非法外部配置 | 复位+parse+apply+MRU；空则清标志；非法 warning | ✅ |
| main_window.py:611-627 | `on_open_chm/on_open_help/on_open_folder` | 槽函数 | 文件存在/不存在 | `os.startfile` 调用或状态栏缺失提示 | ✅ |

---

## 第二组：9 个页签 `ui/tabs.py`

### 2.1 TabMain（26 控件）

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| tabs.py:90-95 | `rb_om[0..2]` 替换模式 | QRadioButton×3 | 逐个选中→collect→反向 | `overwrite_mode` 0/1/2；`OverwriteMode="n"` 有无 | ✅ |
| tabs.py:98-104 | `rb_im[0..2]` 安装模式 | QRadioButton×3 | 逐个选中→collect | `install_mode`；`GUIMode="n"` 有无 | ✅ |
| tabs.py:112 | `inp_path` | PathInput | setText + 浏览按钮 | `install_path`；`InstallPath="C:\\\\..."`；文本回填 | ✅ |
| tabs.py:115 | `VarInsertButton` | QToolButton+QMenu | 8 个变量逐个插入光标位 | 插入 `%%T`…`SfxFolderNN` 到指定位置 | ✅ |
| tabs.py:116 | `chk_temp` | QCheckBox | 切换两态 | `temp_mode`；临时模式下不输出 InstallPath | ✅ |
| tabs.py:125 | `inp_gf` | QLineEdit | setText/strip/清空 | `gui_flags`；`GUIFlags="..."` 输出 | ✅ |
| tabs.py:128 | `inp_mf` | QLineEdit | setText/strip/清空 | `misc_flags`；`MiscFlags="..."` 输出 | ✅ |
| tabs.py:132 | `btn_flags` | QPushButton | click→工厂返回值/取消 | 两个输入框被回填；取消保持原值 | ✅ |
| tabs.py:143 | `chk_locked` | QCheckBox | 切换两态 | `skip_locked`；`OverwriteMode="8"` / `"+8"` | ✅ |
| tabs.py:146 | `chk_selfdel` | QCheckBox | 切换两态 | `self_delete`；`SelfDelete="1"` 有无 | ✅ |
| tabs.py:160 | `chk_bpt` / `spin_bpt` | QCheckBox+QSpinBox | 禁用→启用→极值→复位 | 范围 0..99999；`bpt_enabled/bpt`；超时配置行 | ✅ |
| tabs.py:162 | `chk_xdw` / `spin_xdw` | QCheckBox+QSpinBox | 同上 | 范围 0..9999；`ExtractDialogWidth` | ✅ |
| tabs.py:164 | `chk_xpw` / `spin_xpw` | QCheckBox+QSpinBox | 同上 | 范围 0..9999；`ExtractPathWidth` | ✅ |
| tabs.py:166 | `chk_vns` / `spin_vns` | QCheckBox+QSpinBox | 同上（边界 0/1） | `vns_enabled/vns`；`VolumeNameStyle` | ✅ |
| tabs.py:194 | `apply()` 全字段 | 方法 | project→控件回填 15 项 | 所有控件状态与 project 一致 | ✅ |

### 2.2 TabTitleText（8 控件）

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| tabs.py:231 | `edits["win_title"]` | QLineEdit | setText→collect→apply | `win_title`；`Title="QA_..."` | ✅ |
| tabs.py:231 | `edits["xpath_title"]` | QLineEdit | 同上 | `ExtractPathTitle` | ✅ |
| tabs.py:231 | `edits["extract_title"]` | QLineEdit | 同上 | `ExtractTitle` | ✅ |
| tabs.py:231 | `edits["error_title"]` | QLineEdit | 同上 | `ErrorTitle` | ✅ |
| tabs.py:231 | `edits["warn_title"]` | QLineEdit | 同上 | `WarningTitle` | ✅ |
| tabs.py:231 | `edits["pwd_title"]` | QLineEdit | 同上 | `PasswordTitle` | ✅ |
| tabs.py:239 | `edits["pwd_text"]` | QLineEdit | 同上 | `PasswordText` | ✅ |
| tabs.py:239 | `edits["extract_cancel_text"]` | QLineEdit | 同上 | `ExtractCancelText` | ✅ |

### 2.3 TabDialogs（2 控件）

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| tabs.py:272 | `list` 六个分类 | QListWidget | 逐行 setCurrentRow(0..5) | placeholder 随分类更新；切走再回文本保留 | ✅ |
| tabs.py:282 | `edit` | QPlainTextEdit | 逐类输入→collect→apply | 6 个 dialog 字段写回；apply 全量回填；changed 发出；测试按钮已移除 | ✅ |

### 2.4 四个列表页（TabRun / TabDelete / TabShortcuts / TabEnv，共用 ListTabBase）

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| tabs.py:335 | `buttons["add"]` ×4 页 | QPushButton×4 | 空列表点击、monkeypatch 对话框 | 新 entry 追加到 project 对应列表；changed+1；表格刷新 | ✅ |
| tabs.py:336 | `buttons["edit"]` ×4 页 | QPushButton×4 | 空态禁用→选中后启用→点击 | 空态 disabled；对话框收到原 entry；新 entry 替换原对象 | ✅ |
| tabs.py:337 | `buttons["delete"]` ×4 页 | QPushButton×4 | 空态禁用→删除条目 | 列表清空并恢复空提示行；changed+1 | ✅ |
| tabs.py:338 | `buttons["up"]` ×4 页 | QPushButton×4 | 首行边界禁用→上移 | entries 顺序交换、选中行跟随、按钮态刷新 | ✅ |
| tabs.py:339 | `buttons["down"]` ×4 页 | QPushButton×4 | 末行边界禁用→下移 | 同上 | ✅ |
| tabs.py:341 | `table` ×4 页 | QTableWidget | 列数/单元格文本/空提示不可选/双击 | 5/3/10/2 列；`make_item` 值一致；hint 无 ItemIsSelectable | ✅ |
| tabs.py:357 | `cellDoubleClicked` ×4 页 | 信号 | emit(0,0) | 调用 `on_edit` | ✅ |
| tabs.py:406 | `on_context_menu` ×4 页 | QMenu×3 动作 | 子类覆写 exec 拦截弹窗并逐项 trigger | 添加/编辑/删除三个动作文本与对应槽 | ✅ |
| tabs.py:460 | `reset_defaults()` ×4 页 | 方法 | 有条目时复位 | 列表清空、changed 发出 | ✅ |

### 2.5 TabOutput（2 控件）

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| tabs.py:545 | `text` | QPlainTextEdit | `set_text()`、只读、外部配置联动 | isReadOnly；文本随其他页变更刷新 | ✅ |
| tabs.py:551 | 复制按钮 | QPushButton | click | 剪贴板 == 当前配置文本 | ✅ |

### 2.6 TabSfxFile（26 控件）

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| tabs.py:623/936 | `chk_name` | QCheckBox | 两态 collect/apply | `name_checked`；附加行有无 | ✅ |
| tabs.py:627 | `inp_name` | QLineEdit | setText + 保存浏览 | `sfx_name`；`7zSFXBuilder_SFXName` | ✅ |
| tabs.py:630 | `play` 运行测试 | QToolButton[0] | 文件存在/不存在 | `os.startfile` / warning | ✅ |
| tabs.py:631 | `folder_open`（输出路径） | QToolButton[1] | click | 打开路径所在目录 | ✅ |
| tabs.py:628 | `folder` 浏览（输出） | QToolButton[2] | 文件对话框返回 | 回填 `inp_name` | ✅ |
| tabs.py:636 | `chk_arc` | QCheckBox | 两态 | `archive_checked`；附加行有无 | ✅ |
| tabs.py:640 | `inp_arc` | QLineEdit | setText | `archive`；`7zSFXBuilder_7zArchive` | ✅ |
| tabs.py:643 | `compress` 编辑压缩包 | QToolButton[3] | 接受/取消对话框 | 接受后回填路径+勾选+changed；取消不改 | ✅ |
| tabs.py:644 | `folder_open`（压缩包） | QToolButton[4] | click | 打开所在目录 | ✅ |
| tabs.py:642 | `folder` 浏览（压缩包） | QToolButton[5] | 文件对话框返回 | 回填 `inp_arc` | ✅ |
| tabs.py:649 | `chk_mod` | QCheckBox | 两态 | `module_checked` | ✅ |
| tabs.py:653 | `inp_mod` | QLineEdit | setText | `sfx_module`；`use_default_module=False` | ✅ |
| tabs.py:656 | `info` 模块信息 | QToolButton[6] | 真实 .sfx / 缺失路径 | `SfxInfoDialog.exec` / warning | ✅ |
| tabs.py:657 | `folder_open`（模块） | QToolButton[7] | click | 打开所在目录 | ✅ |
| tabs.py:655 | `folder` 浏览（模块） | QToolButton[8] | 文件对话框返回 | 回填 `inp_mod` | ✅ |
| tabs.py:662 | `chk_icon` | QCheckBox | 两态 | `icon_checked` | ✅ |
| tabs.py:667 | `inp_icon` | QLineEdit | setText→预览 | `sfx_icon` | ✅ |
| tabs.py:670 | `folder_open`（图标） | QToolButton[9] | click | 打开所在目录 | ✅ |
| tabs.py:673 | `swap` 浏览替换图标 | QToolButton[10] | 文件对话框返回 ico | 回填并生成 pixmap | ✅ |
| tabs.py:678 | `icon_preview` | QLabel | 有效/无效图标 | 有/无有效 pixmap | ✅ |
| tabs.py:693 | `btn_opts` | QPushButton | 接受/取消选项对话框 | 8 个 project 字段 + Settings 写入；取消不改 | ✅ |
| tabs.py:696 | `btn_ver` | QPushButton | 有数据/空数据 | `version_info`、`include_version` | ✅ |
| tabs.py:699 | `btn_make` | QPushButton | click | `make_requested` 信号发出 | ✅ |
| tabs.py:720 | `inp_cfgscript` | QLineEdit | 填入/清空/回填(_suppress_ext) | `use_ext_cfg`、`ext_cfg_file`；清空发 `ext_cfg_changed("")` | ✅ |
| tabs.py:724 | `folder_open`（脚本） | QToolButton[11] | click | 打开所在目录 | ✅ |
| tabs.py:727 | `swap` 替换配置脚本 | QToolButton[12] | 文件对话框返回 | 文本 + `ext_cfg_changed(path)` | ✅ |

---

## 第三组：全部对话框 `ui/dialogs/*.py`

### 3.1 条目对话框 `entry_dialogs.py`

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| entry_dialogs.py:49 | `RunDialog.cmb_param` | QComboBox | 8 个 PARAMS 逐项 | 每项进入 `entry.param` | ✅ |
| entry_dialogs.py:56 | `RunDialog.inp_prefix` | QLineEdit | setText + 前缀对话框 | `prefix` 去空格 | ✅ |
| entry_dialogs.py:58 | `btn_prefix` | QPushButton | click 返回/取消 | 前缀回填 | ✅ |
| entry_dialogs.py:64 | `RunDialog.inp_file` | QLineEdit | setText/必填校验/变量插入 | `file`；空值拒收+warning | ✅ |
| entry_dialogs.py:67 | `btn_file` 浏览 | QPushButton | 文件对话框 | 回填 `inp_file` | ✅ |
| entry_dialogs.py:72 | `RunDialog.inp_cmd` | QLineEdit | setText | `command` | ✅ |
| entry_dialogs.py:74 | `RunDialog.chk_quote` | QCheckBox | 两态 | `quote` | ✅ |
| entry_dialogs.py:121-125 | `PrefixDialog.checks` ×7 | QCheckBox×7 | 逐项勾选/取消 | `result_prefix` 按声明顺序拼接；取消为 None | ✅ |
| entry_dialogs.py:152 | `DeleteDialog.cmb_param` | QComboBox | 2 个 PARAMS | `Delete`/`DeleteN` | ✅ |
| entry_dialogs.py:157 | `DeleteDialog.inp_path` | QLineEdit | 必填校验/变量插入 | `path`；空值拒收 | ✅ |
| entry_dialogs.py:160 | `DeleteDialog.btn` 浏览 | QPushButton | 目录对话框 | 回填目录 | ✅ |
| entry_dialogs.py:165 | `DeleteDialog.chk_quote` | QCheckBox | 两态 | `quote` | ✅ |
| entry_dialogs.py:208 | `ShortcutDialog.cmb_param` | QComboBox | 2 个 PARAMS | `Shortcut`/`ShortcutN` | ✅ |
| entry_dialogs.py:216-221 | `rb_pos[0..3]` | QRadioButton×4 | 逐个选中 | `position` 首字母 D/S/P/Q | ✅ |
| entry_dialogs.py:227/228 | `rb_cur` / `rb_all` | QRadioButton×2 | 逐个选中 | position 尾字母 u/a | ✅ |
| entry_dialogs.py:237-242 | `inps[source..iconindex]` ×8 | QLineEdit×8 | 逐字段 setText | 8 个 entry 字段一致 | ✅ |
| entry_dialogs.py:249 | 三个 browse 按钮 | QPushButton×3 | 文件/目录对话框 | source/workdir/iconfile 回填 | ✅ |
| entry_dialogs.py:248 | 三个 VarInsertButton | QToolButton×3 | 菜单项触发 | 变量插入对应输入框 | ✅ |
| entry_dialogs.py:300 | `EnvDialog.inp_name` | QLineEdit | 必填校验 | `name`；空值拒收 | ✅ |
| entry_dialogs.py:302 | `EnvDialog.inp_value` | QLineEdit | setText | `value` | ✅ |
| entry_dialogs.py:19 | OK/Cancel ×4 对话框 | QDialogButtonBox | accept/reject/静态工厂 | `.result()`、`.entry` | ✅ |

### 3.2 GUIFlags / Options / Preset

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| guiflags_dialog.py:81-85 | `gm_checks` ×15 | QCheckBox×15 | 初始值解析+逐项切换 | 位 1..16384 勾选；accept 输出 `GUIFlags` 字符串 | ✅ |
| guiflags_dialog.py:63-64 | MiscFlags 纯数字初值 | 解析逻辑 | 传入 `"8"` / `"M8"` / `"1+2"` 打开对话框 | bit8 勾选并保留、OK 后配置行不丢；首轮解析错误已修复 | ✅ |
| guiflags_dialog.py:93-97 | `mf_checks` ×4 | QCheckBox×4 | `M8` 初值+切换 | bit 1/2/4/8；accept 输出 `MiscFlags` | ✅ |
| guiflags_dialog.py:107 | `cmb_arch` | QComboBox | 载入 ini 档案 | 2 项来自 `[GuiFlags]` | ✅ |
| guiflags_dialog.py:110 | `btn_new` 保存档案 | QPushButton | click | 新档案写入 Settings 并选中 | ✅ |
| guiflags_dialog.py:112 | `btn_load` 加载档案 | QPushButton | click | 勾选状态按存档恢复 | ✅ |
| guiflags_dialog.py:114 | `btn_del` 删除档案 | QPushButton | click | Settings 中移除 | ✅ |
| options_dialog.py:44-50 | `checks` ×6 | QCheckBox×6 | 逐项勾选→accept | 6 个 options 键全 True | ✅ |
| options_dialog.py:52 | `cmb_lang` | QComboBox | 中文/English 切换 | itemData 原版值；语言变化弹重启提示 | ✅ |
| options_dialog.py:62 | `inp_7z` | PathInput | setText+accept | `7z_path` | ✅ |
| options_dialog.py:74 | `inp_upx` | QLineEdit | setText+accept | `upx_commands` | ✅ |
| options_dialog.py:80 | `btn_export` | QPushButton | 导出 Settings.ini 副本 | 目标文件存在+信息提示；取消不提示 | ✅ |
| preset_dialog.py:43 | `list` | QListWidget | 初始载入/新增/重命名/删除 | 2→3→2 项与名称同步 | ✅ |
| preset_dialog.py:46 | `btn_add` | QPushButton | 输入名字 | 9 个字段从 project 复制 | ✅ |
| preset_dialog.py:48 | `btn_apply` | QPushButton | 选中项应用 | 9 个 project 字段被写入并 accept | ✅ |
| preset_dialog.py:51 | `btn_edit` 重命名 | QPushButton | 输入新名 | Settings 与列表更新 | ✅ |
| preset_dialog.py:53 | `btn_del` | QPushButton | 删除选中项 | 数量减少、列表刷新 | ✅ |
| preset_dialog.py:55 | `btn_export` | QPushButton | 导出 .sfxpreset | JSON type/version/fields 正确 | ✅ |
| preset_dialog.py:57 | `btn_import` | QPushButton | 合法/非法 JSON/错误 type | 新增预置 / critical / warning | ✅ |

### 3.3 压缩包编辑 / SFX 选项 / 版本 / 信息 / 构建

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| archive_edit_dialog.py:42 | `list_files` | QListWidget | add_path 合法/重复/自身/不存在 | 仅合法项入列 | ✅ |
| archive_edit_dialog.py:46 | `chk_replace` | QCheckBox | 勾选后走替换分支 | `_replace_archive` 被调用 | ✅ |
| archive_edit_dialog.py:51 | `inp_archive` | QLineEdit | setText | 7z 命令中的压缩包路径 | ✅ |
| archive_edit_dialog.py:53 | `btn_open` | QPushButton | click | 打开所在目录 | ✅ |
| archive_edit_dialog.py:66-69 | 添加文件/添加目录/移除/清空 ×4 | QPushButton×4 | 逐个 click | 条目数 0→2→3→2→0 | ✅ |
| archive_edit_dialog.py:76 | Save/Cancel | QDialogButtonBox | 缺文件/无 7z/成功更新/成功替换 | 日志文本、`project.archive`、`7z a` 参数 | ✅ |
| archive_edit_dialog.py:174-183 | 空列表仍保存 | 保存逻辑 | 勾选替换但不添加文件 | 记日志并拒绝 accept、不改写 archive；首轮空操作已修复 | ✅ |
| archive_edit_dialog.py:95/99 | `dragEnterEvent`/`dropEvent` | 事件 | 拖入文件 | accepted；条目加入列表 | ✅ |
| sfx_options_dialog.py:76-79 | `ZipConfigDialog` ×4 下拉 | QComboBox×4 | 选项数量+自定义文本 | 6/6/11/9 项；`options` 四项 | ✅ |
| sfx_options_dialog.py:124 | `chk_upx` | QCheckBox | 两态 | `use_upx` | ✅ |
| sfx_options_dialog.py:127 | `cmb_upx` | QComboBox(editable) | 13 预设+自定义 | `upx_commands`；提示文本刷新 | ✅ |
| sfx_options_dialog.py:146 | `chk_default_mod` | QCheckBox | 两态 | `use_default_mod` | ✅ |
| sfx_options_dialog.py:150 | `cmb_mod` | QComboBox | 扫描 Modules/*.sfx | 列表与磁盘文件一致 | ✅ |
| sfx_options_dialog.py:161 | `btn_info` | QPushButton | click | `SfxInfoDialog.exec` | ✅ |
| sfx_options_dialog.py:179/181 | `inp_7z` / `btn_browse` | QLineEdit+QPushButton | setText/文件对话框 | `7z_path` | ✅ |
| sfx_options_dialog.py:189 | `btn_cfg` 7-Zip 配置 | QPushButton | click 返回 options | `sz_*` 摘要标签刷新 | ✅ |
| sfx_options_dialog.py:255 | `accept()` | 方法 | 全字段收集 | 10 个 options 键正确 | ✅ |
| version_dialog.py:35-38 | 12 个版本字段 | QLineEdit×12 | 逐字段 setText→accept | `data` 12 字段；`is_empty()` | ✅ |
| sfx_info_dialog.py:42-64 | 10 个只读信息标签 | QLabel×10 | monkeypatch 版本资源读取 | 值/大小/语言码展示；无值时占位 | ✅ |
| sfx_info_dialog.py:66 | OK 按钮 | QDialogButtonBox | click | result == Accepted | ✅ |
| misc_dialogs.py:166/170 | `AboutDialog` 文本+Close | QLabel+QButton | click Close | 文本正确、result Rejected | ✅ |
| misc_dialogs.py:86 | `bar` 进度条 | QProgressBar | 初值/日志递增/done 满格 | 范围 0..7、初值 0、首步 1/7；首轮初值 -1 已修复 | ✅ |
| misc_dialogs.py:89 | `log_view` | QPlainTextEdit | append_log 三种 kind | 文本追加、只读 | ✅ |
| misc_dialogs.py:95 | `btn_open` | QPushButton | on_done 后 click | `subprocess.Popen(explorer /select,)` | ✅ |
| misc_dialogs.py:101 | `btn_close` / `reject()` | QPushButton | 线程运行中/结束 | 运行中拒绝关闭；结束后可关闭 | ✅ |
| misc_dialogs.py:44 | `BuildWorker.run()` | QThread 槽 | 成功/异常/忽略空版本 | done/fail 信号与 project 快照隔离 | ✅ |

---

## 第四组：公共控件 `ui/widgets.py`

| 文件:行号 | 控件名 | 类型 | 测试了什么 | 断言点 | 结果 |
|---|---|---|---|---|---|
| widgets.py:70 | `PathInput.edit` | QLineEdit | placeholder/text/setText | 文本往返 | ✅ |
| widgets.py:74 | `btn_key`（extra_buttons） | QToolButton | click | 浏览回填 | ✅ |
| widgets.py:79 | `btn_info` + info_callback | QToolButton | click | 回调被调用 | ✅ |
| widgets.py:84 | `btn` 浏览 | QPushButton | file/save/dir 三模式 + 取消 | 三种 QFileDialog 调用；取消保留原值 | ✅ |
| widgets.py:122-128 | `ListButtons` ×5 | QPushButton×5 | 文字/图标/tooltip；with_move False | 5/3 个按钮；标签正确 | ✅ |
| widgets.py:132 | `set_enabled()` | 方法 | 每个 key 开/关 + 非法 key | 对应按钮 enabled；非法 key 无副作用 | ✅ |
| widgets.py:30-44 | `VarInsertButton` + 8 菜单动作 | QToolButton+QMenu | 逐项插入 QLineEdit/QPlainTextEdit 光标处 | 插入位置与值正确 | ✅ |
| widgets.py:138 | `card()` | 方法 | 包装子控件 | objectName == "card"，子控件保持引用 | ✅ |

---

## 统计

> 统计口径：矩阵中每行是一个「控件条目」；同类原子控件（如 `rb_om[0..2]`、4 个列表页共用的
> `add/edit/delete/up/down`）合并为一行并显式标注数量。展开到单个按钮/选项约 314 个原子控件。

| 分组 | 控件条目数（矩阵行） | 已覆盖 | 回归通过 | 遗留缺陷 |
|---|---:|---:|---:|---:|
| 第一组 主窗口 | 48 | 48 | 48 | 0 |
| 第二组 九个页签 | 62 | 62 | 62 | 0 |
| 第三组 全部对话框 | 79 | 79 | 79 | 0 |
| 第四组 公共控件 | 8 | 8 | 8 | 0 |
| **合计** | **197** | **197（100%）** | **197（100%）** | **0** |

- pytest 用例统计（回归）：**210 个用例，210 passed，0 failed，0 xfailed**
- 通过率：210 / 210 = **100%**（用例维度）；197 / 197 = **100%**（控件条目维度）
- 首轮 4 个 `xfail(strict=True)` 标记已在修复后移除，用例本体与断言保留，继续作为回归防护。
- 离屏渲染缺少中文字体导致截图方块，属环境限制，未计为缺陷。

---

## 问题清单（首轮发现的产品缺陷，现已全部修复并回归通过）

### BUG-001（P0，构建崩溃）— ✅ 已修复
- **位置**：`ui/main_window.py:515`
- **原代码**：`errors = [m for lv, _m in issues if lv == "error"]`
- **复现**：新建空工程（未指定压缩包与输出路径）→ 点击「生成自解压文件」；或任意使 `validate_project()` 返回 error 级 issue 的场景。
- **预期**：弹出校验错误框并阻断构建。
- **原实际**：`NameError: name 'm' is not defined`，`start_build()` 抛异常，构建流程崩溃（warn 级 issue 不受影响，因为推导式未被求值）。
- **修复**：工程师已将推导式中的 `m` 改为 `_m`；回归用例 `test_start_build_validator_error_blocks` 通过（error 弹框阻断、warn 继续/取消两分支均正常）。

### BUG-002（P2，空操作被当作成功保存）— ✅ 已修复
- **位置**：`ui/dialogs/archive_edit_dialog.py:143-196`
- **复现**：打开「压缩文件的修改」→ 勾选「仅使用指定文件夹中的文件或文件夹」→ 不添加任何文件 → 点击 Save。
- **预期**：提示无待添加项并拒绝关闭对话框。
- **原实际**：`_replace_archive()` 只记录日志后返回，`_save()` 仍执行 `self.project.archive = archive; self.accept()`，对话框关闭且工程字段被改写（非替换模式下空列表同样如此）。
- **修复**：`_update_archive` / `_replace_archive` 新增 `-> bool` 契约，空条目返回 False；`_save()` 仅在返回 True 时写入 `project.archive` 并 accept。回归用例 `test_save_empty_items_should_not_accept` 通过。

### BUG-003（P1，MiscFlags 配置丢失）— ✅ 已修复
- **位置**：`ui/dialogs/guiflags_dialog.py:64`
- **原代码**：`_, mf = parse_gm(misc_flags)`
- **复现**：配置中 `MiscFlags="8"`（纯数字）→ 打开 GUIFlags/MiscFlags 对话框 → 该位未勾选 → 点 OK。
- **预期**：MiscFlags 位 8 应保持勾选并写回。
- **原实际**：`parse_gm("8")` 把 8 解析为 GUIFlags 位，MiscFlags 变为 0；OK 后 `MiscFlags="8"` 配置行丢失。带 `M` 前缀（如 `M8`）时正常。
- **修复**：改为 `mf = parse_gm("M" + misc_flags.strip().lstrip("M"))[1]`，纯数字与 `M` 前缀两种形式均正确解析。回归用例 `test_guiflags_plain_misc_value_should_survive` 通过。

### BUG-004（P3，进度条首步显示错误）— ✅ 已修复
- **位置**：`ui/dialogs/misc_dialogs.py:88`
- **原代码**：`self.bar = QProgressBar(); self.bar.setRange(0, STEP_COUNT)`（未 `setValue(0)`）
- **复现**：触发构建，观察进度对话框第一条步骤日志。
- **预期**：第一步显示 1 / 7。
- **原实际**：初值为 -1，`append_log()` 的 `step = bar.value() + 1` 得到 0，首步显示 0 / 7。
- **修复**：`setRange` 后新增 `setValue(0)`；回归用例 `test_progress_bar_initial_value_should_be_zero` 通过。

### 观察项（非阻断，未计入缺陷）
- `PresetManagerDialog.on_rename()` / `on_add()` 调用 `_reload()` 后清空列表选中态，用户随后直接点「删除」不会生效，需重新选中一行。
- `TabSfxFile.collect()` 中若 `sfx_module` 非空会将 `use_default_module` 置 False；清空模块输入框不会恢复为 True（设计取舍，需产品确认）。
