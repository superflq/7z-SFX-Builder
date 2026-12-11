# 关于 7z SFX Builder（Python 版）

> 本文档对应程序「帮助 → 关于」对话框的产品说明文本，供后续统一更新 UI 文案时参考。
> 当前界面实际文案见 `app/language.py` 的 `about_text` 键（本次整理未改动任何源码）。

## 建议对话框文案

```text
7z SFX Builder v3.0.0.0（Python 版）

为 Oleg Scherbakov 修改版 7z SFX 模块创建与管理自解压配置文件，
并通过 7z 打包、图标与版本信息更新、UPX 压缩和二进制拼接，
一键生成可分发的自解压 EXE。

原版：Igor Rock（SourceForge，v2.1）
AutoIt3 中文化修改版：v2.5.0.5
Python 版：现代化重构（PySide6）

支持中英双语；兼容原版配置文件、Settings.ini 与第三方工具链。
```

## 产品信息

| 项目 | 内容 |
|---|---|
| 名称 | 7z SFX Builder（Python 版） |
| 版本 | v3.0.0.0（自 3.0.0.0 起为 Python 版独立版本线，不再沿用原版标识） |
| 作者 | Python 版：现代化重构实现；原版作者 Igor Rock（SourceForge，v2.1） |
| 技术栈 | Python 3.12.16、PySide6 6.12.1、Qt Fusion 风格 + 自定义 QSS、ctypes（Windows 资源 API） |
| 支持平台 | Windows（图标/版本信息更新依赖 Windows 资源 API） |
| 界面语言 | 简体中文 / English（设置菜单切换，重启生效） |
| 许可 | 待定（TBD） |

## 致谢

- **Igor Rock**：原版工具作者（SourceForge 项目 <https://sourceforge.net/projects/s-zipsfxbuilder/>，v2.1）。
- **中文化修改版作者**：AutoIt3 中文化修改版（v2.5.0.5，已停止维护），[源码归档](https://github.com/superflq/7z-SFX-Builder/releases/tag/v2.5.0.5)。
- **Oleg Scherbakov**：修改版 7z SFX 模块作者。原始 SFX 1.7.0 模块上游：<https://github.com/OlegScherbakov/7zSFX>；最新引用的 SFX 26.06 模块上游：<https://github.com/superflq/7zSFX>。
- **Igor Pavlov**：7-Zip 压缩工具与 7z 格式。
- **UPX 团队**：可执行文件压缩工具。
- **Qt / PySide6 社区**：GUI 框架与工具链。

## 相关链接

- 原版项目主页（v2.1）：<https://sourceforge.net/projects/s-zipsfxbuilder/>
- AutoIt3 中文化修改版源码归档（v2.5.0.5）：https://github.com/superflq/7z-SFX-Builder/releases/tag/v2.5.0.5
- Oleg Scherbakov SFX 模块（原始 1.7.0 上游）：<https://github.com/OlegScherbakov/7zSFX>
- SFX 模块 26.06（最新引用）上游：<https://github.com/superflq/7zSFX>
- SFX Builder 项目主页：<http://sourceforge.net/projects/s-zipsfxbuilder/>
- UPX 官方站点：<http://upx.sourceforge.net>
