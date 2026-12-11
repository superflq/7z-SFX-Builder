# GitHub 仓库与 CI 打包指南

本指南面向项目所有者：维护公开仓库 `superflq/7z-SFX-Builder`，并利用 GitHub Actions 在 Windows 运行器上自动打包、发布可执行的 Windows exe。

## 1. 仓库信息

- 仓库地址：<https://github.com/superflq/7z-SFX-Builder>（账号是 `superflq`，注意与 AutoIt3 中文化修改版的 `superfluq` 区分）
- 默认分支：`main`
- 可见性：建议设为 Public；许可证尚未确定（README 中为「待定」），公开前请由所有者确定并补充 `LICENSE` 文件。

## 2. 入库内容说明

以下目录/文件已随仓库提交，供 CI 打包与发布包开箱使用：

- `3rdParty/`：7z.exe / 7z.dll、10 个 SFX 模块（`Modules/*.sfx`）、UPX、TEST.SFX、两份 CHM 帮助。
  `.gitignore` 中虽有 `*.sfx` 忽略规则，但已加入例外 `!3rdParty/Modules/*.sfx` 与 `!3rdParty/TEST.SFX`，确保模块文件能正常入库。
- `Icon/`：程序图标（`icon.ico` 及各按钮/菜单/工具栏图标）。
- `tests/fixtures/Settings.ini`：真实 GBK 编码设置文件副本，仅作 CI 测试固件（测试断言依赖其预置、MRU 与 GuiFlags 内容）。

`dist/`、`build/`、`test_*.exe`、`CustomArc.7z` 等构建/临时产物已被 `.gitignore` 忽略，**不应提交**。

## 3. CI 自动打包

工作流文件：`.github/workflows/build.yml`，运行器为 `windows-latest`。

触发条件：

- `push` 到 `main` 分支；
- `pull_request` 到 `main` 分支；
- 推送 `v*` 标签（例如 `git tag v3.0.0.0` 后 `git push origin v3.0.0.0`）。

执行流程：

1. `actions/checkout@v4` 检出源码；
2. `actions/setup-python@v5` 安装 Python 3.12；
3. `pip install PySide6 pyinstaller pytest`；
4. 「Prepare test resources」把仓库内的 `3rdParty/`、`Icon/`、`tests/fixtures/Settings.ini` 复制到上级目录，构造出与本机一致的源码布局（测试脚本的 `APP_DIR` 仍指向上级目录，断言全部保持原样）；
5. `python -m pytest tests/test_core.py tests/test_e2e.py -q` 运行测试；
6. `python build_exe.py` 打包，产出 `dist/7z SFX Builder/7z SFX Builder.exe`；
7. `Compress-Archive` 将整个 `dist/7z SFX Builder` 目录压缩为 `7zSFXBuilder-win64.zip`（zip 内自带顶层目录）；
8. `actions/upload-artifact@v4` 上传 zip；
9. 仅当推送 `v*` 标签时，`softprops/action-gh-release@v2` 把 zip 作为 Release 附件发布（工作流已声明 `permissions: contents: write`）。

产物获取：

- 每次构建：在 Actions 对应运行的 Artifacts 区域下载 `7zSFXBuilder-win64`。
- 打标签：在 Releases 页面下载对应版本的 zip 附件。

zip 解压后顶层为 `7z SFX Builder/`，内含 `7z SFX Builder.exe`、`Settings.ini`（由 `Settings.ensure_default()` 生成的干净示例，无绝对盘符、默认中文）、`3rdParty/`、`Icon/` 与 `_internal/`（PyInstaller 运行库与 Qt 插件，必需）。解压后双击 exe 即可运行，无需另行安装 7-Zip / UPX。示例 ini 不读用户目录或注册表；用户删除后程序会在 exe 同级自动重建，已有配置不会被覆盖。

## 4. 本地复现打包

```bash
pip install PySide6 pyinstaller
python build_exe.py
```

产物在 `dist/7z SFX Builder/`，结构与 CI 发布的 zip 一致。该目录不入库。

如需在本地跑与 CI 相同的测试：

```bash
python -m pytest tests/test_core.py tests/test_e2e.py -q
python -m pytest tests/ -q
```

## 5. 首次推送命令（如需重建仓库）

在 GitHub 网页端先创建空仓库（不要勾选初始化 README / LICENSE / .gitignore，避免冲突），然后在本地执行：

```bash
cd <项目目录>/7zSFXBuilderPy
git init
git add .
git commit -m "Initial commit: 7z SFX Builder Python edition"
git branch -M main
git remote add origin https://github.com/superflq/7z-SFX-Builder.git
git push -u origin main
```

如果目录已经是 git 仓库，跳过 `git init`，从 `git add .` 开始即可。后续更新：

```bash
git add .
git commit -m "描述本次改动"
git push
```

## 6. GitHub About 描述文案建议

> 7z SFX Builder 的 Python/PySide6 现代化重构：为 Oleg Scherbakov 修改版 7z SFX 模块创建配置，一键打包自解压 EXE。兼容原版配置与 Settings.ini，9 标签页全功能、中英双语、Windows 平台，GitHub Actions 自动打包发布。

（不超过 350 字符，可直接粘贴到仓库右侧 About 描述框。）

## 7. Topics 建议

在仓库页面 About 区域添加（按需选取 5~20 个）：

```text
python pyqt pyside6 7zip sfx self-extracting-archive installer windows gui desktop-app autobuild github-actions pyinstaller
```

## 8. README 徽章

CI 已配置，README 顶部使用真实工作流徽章（非虚构状态）：

```markdown
![Build & Release](https://github.com/superflq/7z-SFX-Builder/actions/workflows/build.yml/badge.svg)
```

静态徽章（Shields.io 官方服务）可继续保留：

```markdown
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![GUI](https://img.shields.io/badge/GUI-PySide6-41CD52)
```

许可证徽章请在确定许可证后自行替换为对应文案，例如确定 MIT 后可改用 `license-MIT-blue` 形式的静态徽章。
