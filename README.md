# 7z SFX Builder（Python 版）

> 为 Oleg Scherbakov 修改版 7z SFX 模块创建配置、一键打包自解压 EXE 的现代化工具。
> 基于 Python 3.12 + PySide6，对经典 AutoIt3 工具的功能对齐重构。

![Build & Release](https://github.com/superflq/7z-SFX-Builder/actions/workflows/build.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![GUI](https://img.shields.io/badge/GUI-PySide6-41CD52)

## 项目简介

7z SFX Builder 用于生成 7-Zip 自解压模块所需的 `;!@Install@!UTF-8!` 配置文本（安装路径、运行/删除项、快捷方式、环境变量、对话框文案等），并把 SFX 模块、配置文本与 7z 压缩包拼接为可直接分发的 `.exe`。

本仓库是原版工具的 Python / PySide6 重构版：第一版（v1.0）以功能与原版高度对齐为硬目标，用户现有的 `.ini` / `.txt` 配置、含 `7zSFXBuilder_*` 内嵌工程行的 exe、原版 `Settings.ini` 以及 `3rdParty\` 工具链无需改动即可迁移使用；在此之上提供 Fusion 风格 + 自定义 QSS 的现代视觉体验。

## 与原版的关系

- 原版项目：SFX Builder（<https://sourceforge.net/projects/s-zipsfxbuilder/>），原作者 Igor Rock，版本 2.1。
- AutoIt3 中文化修改版（v2.5.0.5）：源码归档发布于本仓库 [Release v2.5.0.5](https://github.com/superflq/7z-SFX-Builder/releases/tag/v2.5.0.5)——本仓库第一版的功能对齐基准；该中文化修改版已废弃、不再维护。
- 本项目是其 Python 3.12 + PySide6 延续实现，自 v3.0.0.0 起采用 Python 版独立版本编号。
- 第一版严格保持信息架构与操作习惯：菜单结构、字段语义与原版一致，老用户可以零学习成本迁移；页签在此基础上做了更名与重排（「文件总览」前置），字段语义不变。
- 兼容性承诺：配置文件往返、原版 `Settings.ini`（节名/键名/编码）、MRU、预置、GUIFlags 档案、第三方工具路径解析均与原版对齐。
- 相关上游（Oleg Scherbakov 修改版 SFX 模块）：
  - 原始 SFX 1.7.0 模块上游：<https://github.com/OlegScherbakov/7zSFX>
  - 最新引用的 SFX 26.06 模块上游：<https://github.com/superflq/7zSFX>

## 功能特性

### 9 个标签页（全功能）

| 标签页 | 主要功能 |
|---|---|
| 文件总览 | 7z 压缩包、SFX 模块（含模块信息）、SFX 输出路径、图标的路径配置与实时预览；每个模块配「测试/打开/替换」等带文字标签的操作按钮；「添加路径到配置文件」选项；7-Zip 压缩选项、版本信息编辑、一键生成 SFX |
| 基本设置 | 替换模式（全部/跳过已有/仅替换旧）、安装模式（正常/禁止取消/静默）、解压路径与临时模式、GUIFlags/MiscFlags 输入及档案按钮、跳过系统锁定文件、解压后删除 SFX、「开始提示」超时、解压对话框宽度、解压路径宽度、分卷名称样式 |
| 标题设置 | 窗口/路径/解压/错误/警告/密码标题，密码说明，解压取消按钮文本（共 8 项） |
| 对话框 | 开始/路径/解压/取消/结束/帮助 6 类提示文本，切换分类自动暂存 |
| 运行 | RunProgram / AutoInstall / ExecuteFile 列表：参数、前缀、路径、命令、引号；增删改、上移下移 |
| 删除 | Delete 列表：参数、路径、引号；增删改、上移下移 |
| 快捷方式 | Shortcut 列表：创建位置/目标用户、来源、命令、目标、描述、名称、工作目录、图标文件/索引；增删改、上移下移 |
| 环境设置 | SetEnvironment 列表：变量名/变量值；增删改、上移下移 |
| 配置脚本 | 只读展示生成的配置文本，一键复制到剪贴板；任意页面修改后实时刷新；全局状态栏同时提供「当前配置脚本」快速入口 |

### 配置与构建

- **配置生成/回填**：`SFXProject` 唯一数据源，界面变更实时派生配置文本；打开配置文件后 9 页字段完整回填，支持 UTF-8 与 ANSI/GBK 编码。
- **构建全流程**：7z 打包（或用现成压缩包）→ 生成配置文本 → 更换图标 → 写入版本信息 → UPX 压缩 → 模块 + 配置 + 压缩包二进制拼接为 EXE。
- **不卡顿**：构建在 `QThread` 后台线程执行，进度对话框提供本地化步骤日志；失败键映射为可读错误提示。
- **文件管理**：打开/重新打开/保存/另存为/关闭、MRU 历史文件、拖拽 `.ini`/`.txt`/`.exe` 打开、拖拽文件夹加入待打包清单、未保存修改确认。
- **实时校验徽标**：构建前校验器按页签归属实时标注问题——页签上显示红点（error，阻断构建）或黄点（warn，可继续），无需点「生成」即可发现配置缺陷。
- **诊断包导出**：构建失败时可在进度对话框一键导出 zip 诊断包（程序/环境信息、构建配置、步骤日志），方便远程排查。
- **命令行无界面构建**：`7z SFX Builder.exe --cli 配置.ini [-o 输出.exe] [--check] [--quiet]`，复用与 GUI 相同的构建引擎，适合脚本与批处理；退出码：0 成功 / 1 校验阻断 / 2 构建失败 / 3 配置无效 / 4 参数错误。
- **预置配置管理**：保存/应用/重命名/删除对话框文本预置，持久化于 `Settings.ini` 的 `Preset_N` 节。
- **预置版本信息**：在「程序选项」或导航栏「预置版本信息」中保存常用版本信息（`Settings.ini` 的 `VersionPreset` 节）；打开 exe 包/配置文件时非空字段按「预置已配置即默认覆盖」原则自动带入「编辑版本信息」，空字段保留原值。「编辑版本信息」还会按输出文件名自动补全空字段（文件说明/产品名/内部名/原始文件名）。
- **程序选项**：默认模块、空版本信息忽略、自动 SFX 路径、覆盖现有文件、7z.exe 路径、导出 Settings.ini 副本等。
- **中英双语**：设置菜单或「程序选项 → 界面语言」切换语言（默认中文，重启生效），全部界面文案经语言字典本地化。
- **Settings.ini 兼容**：原版节名/键名格式读写，可被原版 exe 继续读取。

## 下载预编译版 / 从源码构建

### 下载预编译版（推荐，无需 Python）

1. 打开本仓库的 [Releases 页面](https://github.com/superflq/7z-SFX-Builder/releases)，下载最新版本的 `7zSFXBuilder-win64-vX.Y.Z.Z.zip`（带版本号命名，每个 Release 只有一个资产）。
2. 解压到任意目录（建议路径不含中文与特殊字符）。
3. 进入解压出的 `7z SFX Builder/` 文件夹，双击 `7z SFX Builder.exe` 即可运行。

> 发布方式说明：**纯云端发布**——推送 `v*` 标签后，GitHub Actions 在云端自动完成「测试 → PyInstaller 打包 → 压缩带版本号 zip → 附加到对应 Release」，维护者无需本地环境即可发布；历史版本也可通过 Actions 的 workflow_dispatch 手动补发资产。

zip 解压后顶层为 `7z SFX Builder/`，内含：

```text
7z SFX Builder/
├── 7z SFX Builder.exe   ← 主程序
├── Settings.ini          ← 干净示例配置（Lang=Chinese、7z 路径留空、无绝对盘符、空 MRU/预置）
└── 3rdParty/             ← 7z.exe / upx.exe / Modules（10 个 SFX）/ CHM
```

主程序为 onefile 单文件 exe：窗口图标内嵌于 exe 资源，运行库已打进 exe，无需 `Icon/`、`_internal/` 目录。

无需另行安装 7-Zip 或 UPX。包内 `Settings.ini` 是干净示例配置；若手动删除，程序会在 exe 同级自动重建一份（已有配置绝不覆盖）。界面语言可在设置菜单或「程序选项 → 界面语言」中切换，默认中文、重启后生效。

### 从源码构建 exe

需要 Python 3.12、PySide6 与 PyInstaller：

```bash
pip install PySide6 pyinstaller
python build_exe.py              # onefile 单文件版（默认）
python build_exe.py --onedir     # 目录版：启动更快，exe 与 _internal/ 同级
```

产物位于 `dist/7z SFX Builder/`，内含 `7z SFX Builder.exe` 及同级的 `Settings.ini`、`3rdParty\`，结构与 Releases 中的 zip 完全一致。脚本内部使用 PyInstaller `--onefile --noconsole` 打包（图标内嵌 exe 资源、窗口图标直接读 exe），排除 tkinter/PyQt 等无关库并规避 Qt 冗余依赖（QtQuick/Qml/Pdf/Network/软件渲染 opengl32sw），再自动把仓库内入库的第三方资源复制到发布目录。onefile 模式下每次启动需短暂解压到临时目录，启动稍慢属正常现象。

CI（GitHub Actions，`windows-latest` + Python 3.12 + PyInstaller）会自动完成「测试 → 打包 → 压缩带版本号 zip → 上传 Artifact」，推送 `v*` 标签时还会把 zip 作为 Release 资产发布（纯云端发布，每个 Release 仅一个资产）。另有 `upstream-sync.yml` 工作流每天检查上游 SFX 模块更新并自动开同步 PR。详见 [docs/GITHUB_SETUP.md](docs/GITHUB_SETUP.md)。

## 快速开始

环境要求：Python 3.12.16（推荐）与 PySide6 6.12.1；无其他第三方依赖。仅支持 Windows（图标/版本信息写入依赖 Windows 资源 API）。

```bash
pip install PySide6
```

在项目根目录执行：

```bash
cd <项目目录>/7zSFXBuilderPy
python main.py
```

> 若系统中有多个 Python 版本，请将 `python` 替换为对应的 3.12 解释器路径（例如 Windows 下 `<Python 安装目录>\python.exe`）。

> 目录约定：程序目录（`app_dir`）为 `main.py` 所在目录的**上级目录**（其中含 `3rdParty\`、`Icon\` 与 `Settings.ini`）。`3rdParty\` 与 `Icon\` 已随仓库入库，位于 `7zSFXBuilderPy\` 内；若只克隆仓库而未保留上述上级布局，源码模式会自动回退到仓库根。程序从任意工作目录启动均可正确解析包路径。

## 项目结构

```text
7z SFX Builder/                  ← 程序目录（本机开发时的上级目录）
├── 3rdParty/                    ← 第三方工具与资源（已入库副本见 7zSFXBuilderPy/3rdParty）
├── Settings.ini                 ← 与原版共用的设置文件（用户本地文件，不入库）
├── 截图/                        ← 原版界面截图（不入库）
└── 7zSFXBuilderPy/              ← 本仓库（Python 源码根目录）
    ├── main.py                  ← 程序入口（含 frozen 路径适配）
    ├── build_exe.py             ← PyInstaller 打包脚本
    ├── 3rdParty/                ← 已入库：7z.exe / 7z.dll / Modules/*.sfx / upx.exe / CHM / UPSTREAM_VERSION.txt
    ├── Icon/                    ← 已入库：icon.ico（程序/打包图标）与 icon_24x24.ico（测试用小图标）
    ├── app/                     ← 引擎层：配置生成/解析、构建、设置、语言、资源更新
    ├── ui/                      ← 界面层：主窗口、9 标签页、对话框、控件、主题、图标
    ├── docs/                    ← PRD、架构设计、本仓库指南与产品说明
    ├── tests/                   ← 核心模块与端到端测试（含 CI 测试固件）
    ├── .github/workflows/build.yml        ← CI：测试 + 打包 + 上传 Artifact
    ├── .github/workflows/upstream-sync.yml ← 每日检查上游 SFX 模块更新并自动开同步 PR
    ├── .gitignore
    └── README.md
```

- `app/`：纯逻辑层，不依赖 Qt；对外提供 `SFXProject`、`build_config()`、`parse_config()`、`SFXBuilder`、`Settings` 等。
- `ui/`：PySide6 界面层，只做「控件 ↔ project」搬运，所有功能文本走 `app.language.TR`。
- `docs/PRD.md`：产品需求（P0/P1/P2 功能清单）。
- `docs/ARCHITECTURE.md`：架构设计、类图/时序图与 T1~T16 任务分解。
- `docs/GITHUB_SETUP.md`：仓库维护、CI 自动打包与 tag 发 Release 流程。
- `tests/`：核心模块测试与端到端测试（由 QA 维护）。

## 第三方工具版本维护

随包分发的第三方二进制（7-Zip / UPX / SFX 模块）采用统一的版本选型规则，便于后续升级时保持一致：

> **次新 minor 版本线的最新稳定补丁版本**（latest patch release of the preceding minor line，
> 亦称 "N-1 minor 保守跟随"）：在语义化版本 `MAJOR.MINOR.PATCH` 中，先取官方当前最新主版本线
> 之下相邻的 minor 线（`MINOR - 1`），再取该线内 `PATCH` 最大者。这样既避开最新 minor 线可能
> 引入的兼容性风险，又能获得上一稳定线的全部缺陷修复与安全问题修正，兼顾稳定性与安全性。

- **举例**：官方最新为 `5.3.1` 时，次新 minor 线为 `5.2`，取该线最新补丁 `5.2.1`（而非 `5.3.1`）。
- **架构选择**：UPX 固定使用 `win32`（x86）构建——兼容性最广，32 位与 64 位 Windows 均可运行。
- **来源与校验**：升级一律从官方仓库的 Releases 下载（UPX：<https://github.com/upx/upx/releases>），
  下载后用 Release 资产自带的 `sha256` 摘要比对一致再替换入库二进制，记录版本号与校验值。
- **当前入库版本**：UPX `5.2.1`（`3rdParty/upx.exe`，来自 `v5.2.1` 的 `upx-5.2.1-win32.zip`；自 v3.6.0.0 起 upx.exe 直接位于 3rdParty 根目录，不再放 UPX 子目录）。

## 使用流程

1. **准备配置**：启动后新建工程并逐页填写；或从「文件 → 打开文件」/ MRU / 拖拽载入已有 `.ini` / `.txt` / `.exe`（含内嵌工程行）。
2. **填写各页**：基本设置页设置安装方式，标题设置与对话框页设置文案，运行/删除/快捷方式/环境设置页用左侧按钮（或双击/右键）编辑条目。
3. **查看输出**：「配置脚本」页实时显示生成的配置文本，可用右下角按钮复制到剪贴板；「文件总览」页可指定压缩包、模块、输出路径与图标。
4. **生成 SFX**：点击「生成自解压文件」；后台线程执行构建，进度对话框显示步骤日志，完成后可「打开文件位置」。
5. **保存工程**：「文件 → 保存/另存为」写出配置文本；需要复用文案时通过「预置配置管理」保存预置。

### 配置文件格式

配置文件由 `;!@Install@!UTF-8!` 与 `;!@InstallEnd@!` 包裹，内部为 SFX 模块可识别的指令（示例）：

```ini
;!@Install@!UTF-8!
Title="My Installer"
InstallPath="{app}"
RunProgram="\"setup.exe\" /S"
SetEnvironment="APPHOME={app}"
;!@InstallEnd@!
```

随后可附加本工具识别的工程行（通常用于 `.txt` 工程或 exe 尾部内嵌段），用于下次打开时完整回填界面：

```text
7zSFXBuilder_7zArchive=D:\pkg\app.7z
7zSFXBuilder_SFXModule=7zsd_LZMA2
7zSFXBuilder_SFXName=D:\out\setup.exe
7zSFXBuilder_UseDefMod=7zsd_LZMA2
7zSFXBuilder_7Zip_Level=Ultra
7zSFXBuilder_Res_ProductName=My Installer
```

打开 exe 时，程序以纯 Python 扫描文件中 `;!@Install@!UTF-8!` 段与后续的 `7zSFXBuilder_*` 行来还原工程，无需调用 SFXSPLIT.EXE。

## 致谢与许可

- 原版作者 **Igor Rock**（SourceForge 项目 <https://sourceforge.net/projects/s-zipsfxbuilder/>，v2.1）；AutoIt3 中文化修改版源码归档见 [Release v2.5.0.5](https://github.com/superflq/7z-SFX-Builder/releases/tag/v2.5.0.5)。
- **Oleg Scherbakov** 提供的修改版 7z SFX 模块（<https://github.com/OlegScherbakov/7zSFX>）。
- **7-Zip**（Igor Pavlov）、**UPX** 等优秀开源工具。
- PySide6 / Qt 社区提供的跨平台 GUI 框架。

**许可：待定（TBD）**。本项目尚未确定开源许可证，公开发布前需由项目所有者明确并选择合适许可。随仓库分发的第三方二进制（7-Zip / UPX / SFX 模块）请以其各自许可为准。

## 已知限制

- 语言切换采用「保存设置 + 重启生效」策略，v1 不做运行时热切换。
- 「集成到系统右键菜单」功能已移除（该选项此前仅保存设置、不产生实际效果）。
- 预置配置管理内置 5 套文案方案（标准安装 / 绿色解压 / 静默部署 / 英文安装 / 更新补丁），只读、可应用与导出；用户方案仍可增删改。
- 路径显示简洁化：程序自带资源以 `.\` 相对主程序路径展示，程序临时工作目录（`%TEMP%\7zSFXBuilder_*`）以 `%TEMP%` 环境变量展示，其余路径统一反斜杠分隔；仅影响显示层，工程数据与配置脚本始终保存真实绝对路径。
- 仅支持 Windows：换图标与版本信息写入通过 `ctypes` 调用 Windows 资源更新 API。
- exe 内嵌工程配置目前采用纯 Python 扫描，未接入 SFXSPLIT.EXE 回退；特殊打包方式的 exe 可能无法识别内嵌工程行。
- 用户本地的 `Settings.ini` 与截图仍不入库；CI 使用 `tests/fixtures/Settings.ini` 作为测试固件，发布包首次运行时自动生成 Py 版默认 `Settings.ini`。
