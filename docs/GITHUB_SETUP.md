# GitHub 仓库创建与首次推送指南

本指南面向项目所有者：把 `7zSFXBuilderPy` 目录整理为可公开分享的 GitHub 仓库。

## 1. 仓库名建议

- 首选：`7zSFXBuilderPy`（简洁、与原版 `7zSFX` 区分明确）
- 备选：`7z-sfx-builder-python`、`7zSFXBuilder-PySide6`

建议设为 Public；许可证尚未确定（README 中为「待定」），若计划尽快公开，请先确定许可证并在仓库中补充 `LICENSE` 文件。

## 2. 推送前检查

1. 确认工作目录为本仓库根目录（`7zSFXBuilderPy`）。
2. `.gitignore` 已就位，`__pycache__/`、临时产物不会入库。
3. **本仓库不包含** `3rdParty\`、`Settings.ini`、`截图\`——它们都在上级目录。这是刻意设计：第三方二进制与用户本地设置不入库。
4. 若要在 README 中展示截图，先把图片复制到仓库内 `docs/screenshots/`，并修改 README 中 `../截图/*.png` 的链接为仓库内相对路径。
5. 清理可能残留的测试工程文件（`test_*.exe`、`CustomArc.7z`、`*.log` 等；`.gitignore` 已覆盖）。

## 3. .gitignore 现状

仓库根目录的 `.gitignore` 覆盖三类内容：

- Python 标准忽略：`__pycache__/`、`*.py[cod]`、`.venv/`、`venv/`、`*.egg-info/`、`.pytest_cache/`、`build/`、`dist/` 等。
- 本项目临时产物：`test_*.exe`、`CustomArc.7z`、`ArcFList.lst`、`*.log`、`*.tmp`、`*.bak`、`.claude/` 等。
- 系统文件：`.DS_Store`、`Thumbs.db`。

注意：`*.sfx` 的忽略规则仅影响仓库内的临时副本；真实的 SFX 模块位于上级目录 `3rdParty\Modules\`，不在本仓库中，不受影响。

## 4. 首次推送命令

在 GitHub 网页端先创建空仓库（不要勾选初始化 README / LICENSE / .gitignore，避免与本地冲突），然后在本地执行：

```bash
cd <项目目录>/7zSFXBuilderPy
git init
git add .
git commit -m "Initial commit: 7z SFX Builder Python edition"
git branch -M main
git remote add origin https://github.com/<你的用户名>/7zSFXBuilderPy.git
git push -u origin main
```

如果目录已经是 git 仓库，跳过 `git init`，从 `git add .` 开始即可。后续更新：

```bash
git add .
git commit -m "描述本次改动"
git push
```

## 5. GitHub About 描述文案建议

> 7z SFX Builder 的 Python/PySide6 现代化重构：为 Oleg Scherbakov 修改版 7z SFX 模块创建配置，一键打包自解压 EXE。兼容原版配置与 Settings.ini，9 标签页全功能、中英双语、Windows 平台。

（不超过 350 字符，可直接粘贴到仓库右侧 About 描述框。）

## 6. Topics 建议

在仓库页面 About 区域添加（按需选取 5~20 个）：

```text
python pyqt pyside6 7zip sfx self-extracting-archive installer windows gui desktop-app autobuild
```

## 7. README 徽章建议

仅建议使用静态徽章（Shields.io 官方服务），**不要虚构 CI 构建状态或下载量**；等你配置了 GitHub Actions 再添加对应工作流徽章：

```markdown
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![GUI](https://img.shields.io/badge/GUI-PySide6-41CD52)
```

许可证徽章请在确定许可证后自行替换为对应文案，例如确定 MIT 后可改用 `license-MIT-blue` 形式的静态徽章。
