# 7z SFX Builder Py 版 增量架构设计 + 有序任务分解

- 版本：v1.0
- 日期：2026-12-10
- 作者：高见远（软件架构师）
- 关联：`docs/PRD.md` v0.2（P0 功能清单为实现范围基准）；原版 `7z SFX Builder.au3` v2.5.0.5；截图 1~13（UI 布局基准）
- 代码现状：`7zSFXBuilderPy\` 已有 app/ 引擎 6 个模块 + ui/ 3 个模块共约 2173 行，**全部保留复用，不改行为语义**

---

## 1. 实现方案

**一句话方案**：保留现有 `app/` 引擎与 `ui/` 基础控件，增量补齐 `main.py` 入口、`ui/main_window.py`（主窗口装配 + 9 标签页）与 `ui/dialogs/`（二级对话框包），以 `SFXProject` 为唯一数据源、每页实现 `collect()/apply()` 双向同步、所有 UI 变更实时经 `update_output()` 刷新输出页，SFX 构建放入 `QThread` 后台线程防止 UI 卡死。

**技术选型理由**：

| 决策 | 理由 |
|---|---|
| PySide6 signals/slots | 已有代码全部基于 PySide6 6.12.1（已安装），不引入新依赖 |
| `SFXProject` 唯一数据源 | `build_config()` / `parse_config()` / `SFXBuilder` 均已围绕它实现，UI 层只做「控件 ↔ project」搬运，避免二次建模 |
| 每页 `collect()/apply()` 手动同步而非属性绑定 | 9 页字段总量约 60 个，手动同步直观可控、易调试；避免 QPropertyAnimation/模型绑定带来的隐式耦合 |
| 构建放 `QThread` | `SFXBuilder.build()` 含 7z 打包/UPX/大文件拼接等阻塞 IO，同步执行会冻结 UI；已有 `report(text, kind)` 回调天然适合转为 Qt 信号 |
| 对话框统一约定「传入 entry → 返回 entry」 | 4 个列表页（运行/删除/快捷方式/环境设置）编辑交互完全同构，统一约定后可用同一套按钮/双击/右键逻辑 |
| 语言 v1 启动时确定 | `TR` 字典已实现；运行时热切换需全 UI retranslate，收益低成本高，v1 采用「切换后保存 + 提示重启生效」（见 §8 待明确） |

---

## 2. 文件清单

### 2.1 新增文件

| 文件 | 内容 | 预估行数 |
|---|---|---|
| `main.py` | 入口：`sys.path` 注入项目根 → 读 Settings 语言 → 创建 QApplication → 应用 Fusion + QSS → 创建 MainWindow → 恢复窗口位置 → 进入事件循环 | ~50 |
| `ui/__init__.py` | 包标记（空文件） | 1 |
| `ui/main_window.py` | `MainWindow(QMainWindow)`：菜单栏/工具栏/MRU 子菜单/9 标签页装配/状态栏/右下角重置+复制按钮/拖拽打开/dirty 标记/collect-apply 调度/文件打开保存关流程/构建线程接线 | ~700 |
| `ui/tabs.py` | `BaseTab` + 9 个标签页类：`TabMain`、`TabTitleText`、`TabDialogs`、`TabRun`、`TabDelete`、`TabShortcuts`、`TabEnv`、`TabOutput`、`TabSfxFile`；4 个列表页共用 `ListTabBase` | ~900 |
| `ui/dialogs/__init__.py` | 导出全部对话框类，便于 `from ui.dialogs import XxxDialog` | ~15 |
| `ui/dialogs/entry_dialogs.py` | `RunDialog` / `DeleteDialog` / `ShortcutDialog` / `EnvDialog`（4 个条目编辑器，统一「传 entry 返回 entry」约定） | ~260 |
| `ui/dialogs/version_dialog.py` | `VersionInfoDialog`（12 个版本信息字段编辑器） | ~120 |
| `ui/dialogs/sfx_options_dialog.py` | `SfxOptionsDialog`（7-Zip 压缩参数：等级/方式/字典/固实，对应截图 13） | ~110 |
| `ui/dialogs/guiflags_dialog.py` | `GuiFlagsDialog`（15 项 GUIFlags 复选 + MiscFlags 输入 + 档案保存/加载，对应截图 12） | ~150 |
| `ui/dialogs/preset_dialog.py` | `PresetManagerDialog`（预置列表 + 保存/加载/删除/重命名） | ~150 |
| `ui/dialogs/options_dialog.py` | `OptionsDialog`（程序选项 6 项 + 7z.exe 路径 + 导出设置） | ~130 |
| `ui/dialogs/misc_dialogs.py` | `AboutDialog`、`BuildProgressDialog`（进度条 + 步骤日志列表，P1-8） | ~150 |

> 注：若工程师实现中发现 `ui/tabs.py` 过大（>1200 行），允许拆为 `ui/tabs/` 包（每页一文件），类名与接口约定不变。

### 2.2 修改文件（明确修改点）

| 文件 | 修改点 |
|---|---|
| `ui/widgets.py` | 导入统一：`from .theme import ACCENT` / `from .icons import get_icon` / `from app.language import TR` 三种混用 → 全部改为 `from ui.theme import ACCENT`、`from ui.icons import get_icon`、`from app.language import TR`（绝对导入，见 §7）；另：`PathInput` 的 `extra_buttons` 分支中 `btn_info.clicked.connect(lambda: None)` 占位连接改为可注入回调参数 `info_callback=None`；`ListButtons` 增加每按钮 `setEnabled()` 快捷方法供列表页随选中态刷新 |
| `app/language.py` | 无需修改（如需补充缺失文案键，允许追加 zh/en 键值，不改 `TR` 访问器签名） |
| `app/settings.py` | 仅追加（可选）：`save_window_pos(x, y)` 便捷方法；其余不动 |
| `app/` 其余模块 | **零修改**。app 包内部相对导入（`from .config_builder import ...`）保持原样——app 包对 ui 是黑盒，对外只暴露 `SFXProject` 等公开类型 |

---

## 3. 数据结构与接口

### 3.1 类图

```mermaid
classDiagram
    class SFXProject {
        <<dataclass · app/config_builder.py · 已有>>
        overwrite_mode: int
        install_mode: int
        install_path: str
        gui_flags: str
        misc_flags: str
        run_entries: list~RunEntry~
        delete_entries: list~DeleteEntry~
        shortcut_entries: list~ShortcutEntry~
        env_entries: list~EnvEntry~
        archive/sfx_module/sfx_name/sfx_icon: str
        version_info: VersionInfo
        sz_level/sz_method/sz_dict/sz_block: str
    }

    class MainWindow {
        <<QMainWindow · ui/main_window.py · 新增>>
        +project: SFXProject
        +settings: Settings
        +tabs: list~BaseTab~
        +cur_file: str
        +dirty: bool
        +collect_all() void
        +apply_all() void
        +update_output() slot
        +mark_dirty() slot
        +open_file(path) void
        +save_file(path) void
        +close_file() void
        +rebuild_mru_menu() void
        +start_build() void
        +on_build_log(str, int) slot
        +on_build_done(str) slot
        +on_build_error(str) slot
        +dragEnterEvent(e) void
        +dropEvent(e) void
        +closeEvent(e) void
    }

    class BaseTab {
        <<QWidget · ui/tabs.py · 新增抽象>>
        +changed Signal()
        +collect(project: SFXProject)* void
        +apply(project: SFXProject)* void
        +reset_defaults()* void
    }

    class ListTabBase {
        <<ui/tabs.py>>
        +table: QTableWidget
        +buttons: ListButtons
        +on_add/on_edit/on_delete()*
        +on_move(delta) void
        +refresh_table()*
        +selection_state() void
    }

    class TabDialogs {
        +current_key: str
        +on_test() void
    }

    class TabSfxFile {
        +on_sfx_options() void
        +on_edit_version() void
        +on_make_sfx() void
        +on_module_info() void
    }

    class EntryDialog {
        <<QDialog · ui/dialogs/entry_dialogs.py>>
        +get_entry(entry) $ EntryDialog
        +entry: RunEntry|DeleteEntry|ShortcutEntry|EnvEntry
    }

    class VersionInfoDialog {
        +get_data(vi: VersionInfo) $ VersionInfoDialog
    }

    class SfxOptionsDialog {
        +get_options(level, method, dict, block) $ SfxOptionsDialog
    }

    class GuiFlagsDialog {
        +get_flags(gui_flags, misc_flags) $ GuiFlagsDialog
    }

    class PresetManagerDialog {
        +settings: Settings
        +on_save_preset() void
        +on_load_preset() void
    }

    class OptionsDialog {
        +get_options(main_opts: dict) $ OptionsDialog
    }

    class BuildProgressDialog {
        +log_requested Signal(str, int)
        +finished_ok Signal(str)
        +failed Signal(str)
        +append_log(str, int) slot
    }

    class BuildWorker {
        <<QThread · ui/dialogs/misc_dialogs.py>>
        +project: SFXProject
        +app_dir: str
        +log Signal(str, int)
        +done Signal(str)
        +fail Signal(str)
        +run() void
    }

    MainWindow *-- BaseTab : tabs[9]
    BaseTab <|-- ListTabBase
    ListTabBase <|-- TabRun
    ListTabBase <|-- TabDelete
    ListTabBase <|-- TabShortcuts
    ListTabBase <|-- TabEnv
    BaseTab <|-- TabMain
    BaseTab <|-- TabTitleText
    BaseTab <|-- TabDialogs
    BaseTab <|-- TabOutput
    BaseTab <|-- TabSfxFile
    MainWindow --> SFXProject : project（唯一数据源）
    BaseTab ..> SFXProject : collect/apply 读写
    EntryDialog ..> SFXProject : entry 往返
    VersionInfoDialog ..> SFXProject : version_info
    SfxOptionsDialog ..> SFXProject : sz_* 四字段
    GuiFlagsDialog ..> SFXProject : gui_flags/misc_flags
    PresetManagerDialog ..> SFXProject : 对话框文本 10 字段
    OptionsDialog ..> Settings : main opts 往返
    TabSfxFile ..> BuildProgressDialog
    BuildProgressDialog *-- BuildWorker
    BuildWorker ..> SFXBuilder : report 回调 → log 信号
```

### 3.2 双向同步机制约定

1. **控件 → project（collect）**：每个 Tab 实现 `collect(project)`，把当前控件状态写入 `project` 对应字段；MainWindow 在「生成 SFX / 测试 / 保存 / 复制到剪贴板 / 输出刷新」前统一调用 `collect_all()`。
2. **project → 控件（apply）**：每个 Tab 实现 `apply(project)`，打开/重新打开/关闭/重置当前页后由 MainWindow 调 `apply_all()` 全量回填。
3. **实时刷新**：每个 Tab 的所有可编辑控件 `textChanged/currentIndexChanged/toggled/itemChanged` 等统一连到 Tab 自己的 `changed` 信号 → MainWindow 的 `update_output()` 槽；`update_output()` 内部：`collect_all() → build_config(project) → 输出页 setPlainText(basic) → 状态栏 dirty 标记`。配置生成耗时 <1ms，无需防抖。
4. **列表页数据**：4 个列表页的 entries 直接存于 `project.run_entries` 等；对话框确定后按选中行写回 list 并 `refresh_table()` + 发 `changed`。
5. **重置当前页**：MainWindow 取当前 Tab，调用其 `reset_defaults()`（= apply(全新默认字段的临时 project) + 发 changed）。

### 3.3 对话框输入/输出约定

统一约定：**静态工厂 `XxxDialog.get_xxx(parent, 当前值...) -> 自身实例或 None`**；`exec()` 返回 Accepted 时调用方读取 `.entry/.data/.options` 属性；Rejected 返回 None（或调用方检查 `result()`）。对话框内部不直接读写 `project`（PresetManagerDialog 除外，它需要 `settings` 持久化），保证可独立测试。

---

## 4. 程序调用流程

### 4.1 配置文件打开流程

```mermaid
sequenceDiagram
    participant U as 用户（菜单/拖拽/MRU）
    participant MW as MainWindow
    participant CL as app.config_loader
    participant CB as app.config_builder
    participant TAB as 9×BaseTab

    U->>MW: open_file(path) / dropEvent
    MW->>MW: 未保存修改? 弹「保存/放弃/取消」
    alt 取消
        MW-->>U: 中止
    end
    MW->>CL: detect exe or ini?
    alt exe（含内嵌工程）
        MW->>CL: extract embedded 7zSFXBuilder_* 行
    end
    MW->>CL: load_config_file(path, project)
    CL->>CB: parse_config(text, project) 回填全部字段
    MW->>TAB: apply_all()（9 页全量回填）
    MW->>MW: cur_file=path, dirty=False
    MW->>MW: MRU 更新 → Settings.save_mru → rebuild_mru_menu
    MW->>TAB: TabOutput 刷新显示 full 配置
    MW-->>U: 状态栏显示文件路径
```

### 4.2 生成 SFX 流程（含 QThread）

```mermaid
sequenceDiagram
    participant U as 用户
    participant MW as MainWindow
    participant DLG as BuildProgressDialog
    participant WK as BuildWorker(QThread)
    participant SB as app.sfx_maker.SFXBuilder

    U->>MW: 点击「生成自解压文件」
    MW->>MW: collect_all()（先收集 UI → project）
    MW->>MW: 校验：archive/files_to_archive 至少其一；files+archive 同有时弹选择框
    MW->>DLG: 创建并 show()（模态进度对话框）
    DLG->>WK: start(project 副本, app_dir)
    loop 构建各步骤
        WK->>SB: build()（report 回调）
        SB-->>WK: report(key, kind)
        WK-->>DLG: log 信号(key, kind)
        DLG->>DLG: append_log(本地化文本) + 进度步进
    end
    alt 成功
        WK-->>DLG: done(exe_path)
        DLG->>DLG: 显示完成 + 「打开文件位置」按钮
        DLG-->>MW: 关闭
    else 失败（MakeSFXError）
        WK-->>DLG: fail(err_key)
        DLG-->>U: QMessageBox 错误（TR 本地化错误键）
    end
```

要点：传给 worker 的是 `copy.deepcopy(project)` 快照，构建期间用户继续编辑不互相干扰；worker 内不得触碰任何 QWidget。

### 4.3 测试流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant MW as MainWindow
    participant RT as app.sfx_maker.run_test

    U->>MW: 对话框页「测试」按钮 / 工具栏测试
    MW->>MW: collect_all() → build_config(project)[0] 取 basic
    MW->>RT: run_test(app_dir, config_text, d_index 1~6)
    RT->>RT: 写临时 config → Popen(TEST.SFX -sfxtest:...)
    RT-->>MW: 返回 PID（非阻塞，进程独立运行）
    MW-->>U: TEST.SFX 弹出对应对话框供预览
```

`run_test` 的 `Popen` 立即返回，无需线程；TEST.SFX 不存在时弹 `MakeSFXError("sfxmod_missing")` 对应错误。

---

## 5. 有序任务列表（Task #3 工程师实现顺序）

依赖记法：【依赖 T-x】。每个任务完成后应可独立运行/冒烟验证。

| # | 任务 | 文件 | 验收标准 |
|---|---|---|---|
| T1 | 入口与导入统一 | 新建 `main.py`、`ui/__init__.py`；修改 `ui/widgets.py` 导入 | `python main.py` 能启动空窗口（先只建 MainWindow 骨架占位）；widgets.py 无相对/绝对混用；程序从项目根以外目录运行亦正常（sys.path 注入） |
| T2 | TabMain 主菜单页 | `ui/taps.py`→`ui/tabs.py`：`BaseTab`、`TabMain` | 替换/安装模式单选、解压路径+临时模式、GUIFlags/MiscFlags 输入+档案按钮（对话框可先占位）、5 个复选+数字微调、collect/apply 往返不失真；`BaseTab.changed` 正确发射 |
| T3 | TabTitleText 标题\文本页 | `ui/tabs.py` | 8 个文本字段分组布局对齐截图 2；collect/apply 往返一致 |
| T4 | TabDialogs 对话框页 | `ui/tabs.py` | 左侧 6 分类列表 + 右侧多行编辑 + 测试按钮接 `run_test`（TEST.SFX 缺失时报错）；切换分类时暂存/恢复文本（存于 project 六个字段） |
| T5 | 4 个列表页框架 | `ui/tabs.py`：`ListTabBase`、`TabRun/TabDelete/TabShortcuts/TabEnv` | 每页表格列数/表头与 PRD P0-8~11 一致；ListButtons 布局正确；增删改上移下移的槽已接（编辑对话框可先弹占位）；选中态驱动按钮 enable/disable |
| T6 | TabOutput 输出页 | `ui/tabs.py` | 只读 QPlainTextEdit 展示 basic 配置 + 「复制到剪贴板」按钮；随任意 Tab 变更实时刷新 |
| T7 | TabSfxFile 自解压文件页 | `ui/tabs.py` | 5 个 PathInput（配置文件/7z 包/模块/SFX 路径/图标）+ 4 个「添加路径到配置文件」复选 + 3 个动作按钮（对话框先占位）+ 模块信息按钮；「使用选中的配置文件」复选控制配置文件行 enable |
| T8 | 4 个条目编辑对话框 | `ui/dialogs/entry_dialogs.py` | RunDialog（参数/前缀/路径/命令/引号）、DeleteDialog（参数/路径/引号）、ShortcutDialog（10 字段）、EnvDialog（名/值）；「传 entry 返回 entry」约定；确定校验必填（路径非空） |
| T9 | 列表页 ↔ 对话框接线 | 修改 `ui/tabs.py` | 4 个列表页 添加/编辑/删除/上移/下移 全部接通 entries 并实时刷新输出页；双击行=编辑、右键菜单等价（P1-5） |
| T10 | VersionInfoDialog + SfxOptionsDialog | `ui/dialogs/version_dialog.py`、`ui/dialogs/sfx_options_dialog.py` | 版本 12 字段编辑往返；7-Zip 选项 4 项写入 project.sz_*；空版本信息按 `IgnoreEmptyVersData` 选项处理 |
| T11 | GuiFlagsDialog + PresetManagerDialog | `ui/dialogs/guiflags_dialog.py`、`ui/dialogs/preset_dialog.py` | 15 项 GUIFlags 位运算往返（数值↔复选）、MiscFlags、档案保存/加载（Settings.load_gmflags/save_gmflags）；预置管理器保存当前对话框文本 10 字段/加载回填/删除，持久化 Settings Preset_N |
| T12 | OptionsDialog + AboutDialog | `ui/dialogs/options_dialog.py`、`ui/dialogs/misc_dialogs.py`（About 部分） | 6 个程序选项复选 + 7z.exe 路径选择 + 导出设置（另存 Settings.ini 副本）；确定后写入 settings 并 save_main |
| T13 | MainWindow 装配 | `ui/main_window.py` | 菜单（文件/设置/帮助结构与 PRD §4.1 一致）、工具栏 8 动作、9 标签页顺序、状态栏、右下角「重置当前页/复制配置」按钮；collect_all/apply_all/update_output/mark_dirty 联动；修改后标题带 `*` |
| T14 | 文件管理接线 | `ui/main_window.py` | 打开（ini/exe 内嵌行）/重新打开(E)/保存/另存为/关闭；保存时写 full 配置 + `7zSFXBuilder_*` 行；MRU 子菜单（含清除列表）；拖拽 .ini/.exe 打开（P0-17）；未保存关闭确认（P1-7） |
| T15 | 构建线程接线 | `ui/dialogs/misc_dialogs.py`（BuildWorker/BuildProgressDialog）+ `ui/main_window.py` | 「生成自解压文件」走 QThread；进度对话框步骤日志本地化、错误键→TR 文本弹窗；构建期间主窗口动作按钮禁用、结束后恢复；「打开文件位置」可用 |
| T16 | 收尾联动 | `ui/main_window.py`、`main.py` | 语言菜单切换（保存 Settings.Lang + 提示重启生效）；帮助菜单 EN/CN CHM、主页、3rd Party 三个子项（打开 3rdParty 目录）、关于；窗口位置持久化 XPos/YPos；启动时按选项自动选默认模块/自动 SFX 路径生效 |

关键依赖链：T1 → T2~T7（页框架，彼此可并行）→ T8~T12（对话框，依赖对应页存在）→ T9/T13（接线）→ T14 → T15 → T16。

---

## 6. 依赖包列表

| 包 | 版本（本机已装） | 用途 |
|---|---|---|
| PySide6 | 6.12.1 | 全部 GUI（Widgets/Core/Gui/Svg） |
| Python 标准库 | 3.12.16 | dataclasses/configparser/ctypes/subprocess/tempfile 等，无需额外安装 |

无其他第三方依赖。打包分发（如需 PyInstaller 单文件）属后续版本，不在本设计范围。

---

## 7. 共享知识（跨文件约定）

1. **导入风格**：全部使用**绝对导入**——app 内 `from app.config_builder import SFXProject`（app 包内部文件之间的相对导入 `from .xxx import` 保留不动，仅对外使用者用绝对路径）；ui 内一律 `from ui.theme import ...`、`from app.language import TR`。`main.py` 开头：
   ```python
   import os, sys
   sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
   ```
   保证任意工作目录运行均可解析 `app`/`ui` 包。
2. **语言机制**：v1 启动时由 `Settings.load_main()["lang"]`（"Chinese"/"English"）确定 `TR` 语言，运行期间不热切换；设置菜单语言项 = 写回 `Lang` 键 + 弹提示「重启后生效」。新增文案一律先查 `language.py` 已有键（如 `btn_add`/`col_param`），缺失键追加到 zh/en 两个字典，禁止在 UI 代码里硬编码中文。
3. **SFXProject 是唯一数据源**：任何功能不得在 UI 层维护第二份配置状态副本；输出页文本、测试文本、构建输入全部由 `build_config(project)` 派生。构建线程使用 `copy.deepcopy(project)` 快照。
4. **错误键约定**：`MakeSFXError.message` 是本地化键（如 `"arc_fail"`、`"no_7z"`），UI 层负责经 `TR` 转为用户文案并弹窗；`report(key, kind)` 的 kind：0=步骤开始、1=成功、2=警告/失败，BuildProgressDialog 据此选日志图标与颜色。
5. **report 键 → 文案映射表**（放 `ui/dialogs/misc_dialogs.py` 顶部常量 `STEP_TEXT`）：`prepare/create_arc/arc_ok/file_missing/icon/icon_ok/icon_fail/version/version_ok/version_fail/upx/upx_ok/upx_fail/build/done/no_7z`，映射到 TR 键，缺失键追加进 language.py。
6. **第三方工具路径**：一律经 `app_dir + "3rdParty"` 推导（`SFXBuilder` 已封装），UI 层不得自行拼接 `C:\Program Files` 等绝对路径；`app_dir` = main.py 所在目录。
7. **Settings.ini 兼容**：读写仅通过 `app.settings.Settings`；节名/键名与原版一致（Main/7-Zip/MRUList/Preset_N/GuiFlags*），编码 UTF-8，`space_around_delimiters=False`；Py 版写回的 ini 必须能被原版 exe 继续读取（验收时与原版互读测试）。
8. **控件复用**：路径输入一律用 `PathInput`；列表页操作按钮一律用 `ListButtons`；卡片容器用 `card()`；图标一律 `get_icon(name, size, color)`，新增图标加进 `icons.py` 的 ICONS 字典（内联 SVG，不引位图）。
9. **QSS/样式**：统一 `from ui.theme import *` 使用常量；新对话框 `setObjectName` 遵循 theme.py 既有命名（`card`/`iconBtn` 等），不写内联 stylesheet（强调色动态值除外）。

---

## 8. 待明确事项（遗留决策默认值，工程师可按默认执行）

| # | 事项 | 默认决策 |
|---|---|---|
| 1 | 「集成到系统右键菜单」实现方式 | P0 保留选项复选框（存 Settings）；实际注册表写入（HKCU\Software\Classes\*\shell\...）若工作量超 0.5 天则选项只存不生效，代码留 TODO，归入后续版本 |
| 2 | UPX / SFXSPLIT.EXE 具体命令行参数 | 以 `7z SFX Builder.au3` 源码逐条核对为准（`_UPX`/`_SFXSplit` 相关 Func）；SFXSPLIT 仅在「打开 exe 内嵌配置」时用，若 Py 版已用纯 Python 提取内嵌行则不调用 SFXSPLIT |
| 3 | 「输出」页可否编辑 | 只读 + 复制按钮（P2 再议编辑回填） |
| 4 | 语言热切换 | v1 重启生效（见 §7.2）；retranslate 框架留 P2 |
| 5 | exe 内嵌工程行提取 | 优先纯 Python 解析 exe 末尾 `;!@Install@!` 段与 `7zSFXBuilder_*` 行；解析失败再回退调用 SFXSPLIT.EXE |
| 6 | files_to_archive 与 archive 同时存在 | 引擎默认用现成压缩包（`sfx_maker.py:95`）；UI 层在构建前检测到此情形时弹选择框询问，结果写回 project（清空其一） |
| 7 | 设置菜单「帮助(P) EN/CN」 | 打开 `3rdParty\` 下对应 CHM（`os.startfile`），文件缺失时状态栏提示而非弹窗 |
