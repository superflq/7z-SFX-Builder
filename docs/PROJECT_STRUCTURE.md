# 项目结构与数据流

本仓库为 `7z SFX Builder` 的 Python/PySide6 重构版源码根目录（`7zSFXBuilderPy\`）。
仓库外（`app_dir` = 上级目录）放置第三方工具、设置文件与截图，保证用户零迁移。

## 目录树

```text
7z SFX Builder/                       ← app_dir（程序目录，非本仓库）
├── 3rdParty/                         ← 7z.exe、Modules/*.sfx、UPX、TEST.SFX、CHM 帮助
├── Settings.ini                      ← 原版格式设置（Main/7-Zip/MRUList/Preset_N/GuiFlags）
├── 截图/                             ← 原版界面截图 1~13（仓库外）
└── 7zSFXBuilderPy/                   ← 本仓库
    ├── main.py                       ← 入口：sys.path 注入、语言初始化、QApplication/Fusion/QSS、主窗口
    ├── .gitignore                    ← Python 标准忽略 + 项目临时产物忽略
    ├── README.md                     ← 项目介绍、功能、快速开始、使用流程
    ├── app/                          ← 引擎层（纯逻辑，不依赖 Qt）
    │   ├── __init__.py               ← 包标记
    │   ├── config_builder.py         ← SFXProject 及条目数据类、build_config() 配置生成
    │   ├── config_loader.py          ← parse_config()/load_config_file() 配置回填，UTF-8/GBK 兼容
    │   ├── language.py               ← 中英文文案字典与 TR 访问器
    │   ├── settings.py               ← Settings.ini 读写：程序选项、MRU、预置、GUIFlags 档案
    │   ├── sfx_maker.py              ← SFXBuilder 构建流程、MakeSFXError、run_test()（TEST.SFX）
    │   └── win_resources.py          ← ctypes 更新 PE 图标与版本信息资源（仅 Windows）
    ├── ui/                           ← 界面层（PySide6）
    │   ├── __init__.py               ← 包标记
    │   ├── theme.py                  ← 主题色常量与全局 QSS
    │   ├── icons.py                  ← 内联 SVG 图标集与渲染函数
    │   ├── widgets.py                ← PathInput 路径输入、ListButtons 列表操作按钮、card 卡片容器
    │   ├── tabs.py                   ← BaseTab/ListTabBase 与 9 个标签页
    │   ├── main_window.py            ← MainWindow：菜单/工具栏/标签页/状态栏/文件管理/构建接线
    │   └── dialogs/                  ← 二级对话框包
    │       ├── __init__.py           ← 统一导出对话框类
    │       ├── entry_dialogs.py      ← 运行/删除/快捷方式/环境变量 4 种条目编辑器
    │       ├── version_dialog.py     ← 12 字段版本信息编辑器
    │       ├── sfx_options_dialog.py ← 7-Zip 压缩等级/方式/字典/固实选项
    │       ├── guiflags_dialog.py    ← 15 项 GUIFlags + 4 项 MiscFlags 与档案管理
    │       ├── preset_dialog.py      ← 预置管理器（10 个对话框文本字段）
    │       ├── options_dialog.py     ← 程序选项、7z.exe 路径、导出设置
    │       └── misc_dialogs.py       ← 关于对话框、BuildWorker(QThread)、构建进度对话框
    ├── docs/                         ← 产品与工程文档
    │   ├── PRD.md                    ← 产品需求（P0/P1/P2 清单）
    │   ├── ARCHITECTURE.md           ← 架构设计、接口约定、T1~T16 任务分解
    │   ├── ABOUT.md                  ← 「关于」对话框产品说明文本
    │   ├── GITHUB_SETUP.md           ← GitHub 仓库创建与首次推送指南
    │   └── PROJECT_STRUCTURE.md      ← 本文档
    └── tests/                        ← 核心模块测试与端到端测试（QA 维护）
```

## 模块职责速查

| 模块 | 一句话职责 |
|---|---|
| `main.py` | 程序启动、依赖路径解析、语言与主题初始化 |
| `app/config_builder.py` | 定义 `SFXProject` 唯一数据源并生成 SFX 配置文本 |
| `app/config_loader.py` | 将配置文本解析回填到 `SFXProject` |
| `app/language.py` | 中英文文案字典与 `TR()` 本地化访问器 |
| `app/settings.py` | 以原版格式读写 `Settings.ini`（选项/MRU/预置/档案） |
| `app/sfx_maker.py` | 7z 打包、拼接、图标、版本、UPX 的完整构建引擎与 TEST.SFX 调用 |
| `app/win_resources.py` | 通过 Windows 资源 API 替换 EXE 图标与版本信息 |
| `ui/theme.py` / `ui/icons.py` | 统一视觉：QSS 主题与内联 SVG 图标 |
| `ui/widgets.py` | 可复用复合控件：路径输入、列表按钮组、卡片容器 |
| `ui/tabs.py` | 9 个标签页的控件布局与 `collect()`/`apply()` 双向同步 |
| `ui/main_window.py` | 主窗口装配、文件/设置/帮助菜单、状态栏、拖拽与构建调度 |
| `ui/dialogs/*` | 各类二级对话框，统一「传入当前值、返回编辑结果」约定 |
| `tests/*` | 自动化验证配置引擎与界面流程 |

## 数据流

### 1. 核心原则

`SFXProject`（`app/config_builder.py`）是**唯一数据源**：UI 层不维护第二份配置状态。
每个标签页实现两个方向的操作：

- `collect(project)`：控件 → project
- `apply(project)`：project → 控件

`BaseTab.changed` 信号统一连接主窗口 `update_output()`；任何页面改动都会实时刷新输出页。

### 2. 编辑与输出

```mermaid
flowchart LR
    U[用户编辑控件] -->|changed 信号| MW[MainWindow.update_output]
    MW --> CA[collect_all: 9 页 collect → SFXProject]
    CA --> BC[build_config]
    BC --> OUT[TabOutput 只读展示 basic 配置]
    BC --> TXT[保存/复制/测试文本]
```

### 3. 打开配置

```mermaid
flowchart LR
    F[.ini/.txt/.exe 文件] --> CL[parse_config / load_config_file]
    CL --> P[SFXProject 回填]
    P --> AA[MainWindow.apply_all: 9 页 apply]
    AA --> UI[界面字段还原]
```

exe 场景先由 `MainWindow._read_config_text()` 以纯 Python 提取 `;!@Install@!UTF-8!` 段及后续 `7zSFXBuilder_*` 工程行，再走同一解析路径。

### 4. 构建

```mermaid
flowchart LR
    UI[界面] --> CA[collect_all]
    CA --> CP[deepcopy(SFXProject) 快照]
    CP --> WK[BuildWorker QThread]
    WK --> SB[SFXBuilder.build]
    SB --> LOG[log 信号 → BuildProgressDialog 步骤日志]
    SB --> EXE[输出 EXE]
    LOG --> DONE[done/fail 信号 → 结果弹窗 / 打开文件位置]
```

构建期间主窗口动作按钮禁用；worker 中只持有 project 快照，不触碰任何 QWidget。
