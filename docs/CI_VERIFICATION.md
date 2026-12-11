# CI 打包工作流与产物独立验证报告（严过关 / QA）

- 日期：2026-12-11
- 验证对象：7zSFXBuilderPy 新增「GitHub Actions 在线打包 + 便携化 + 语言切换」
- 方法：怀疑视角独立复验，不采信工程师自验结论；全部证据为本机实测。
- 测试环境：Windows 11，Python 3.12.16，PySide6 6.12.1，PyInstaller onedir 产物。

## 一、用例表

| 编号 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| A1 | dist/7z SFX Builder/ 结构核验 | ✅ PASS | exe(1,883,511B)、Settings.ini、3rdParty 递归 19 文件、Icon 递归 35 文件、_internal 含 PySide6/plugins（platforms 含 qwindows.dll、styles、imageformats、iconengines）齐全 |
| A2 | 模拟 workflow Compress-Archive → Expand-Archive 往返 | ✅ PASS | zip 顶层唯一目录 `7z SFX Builder/`；解压后共 223 文件；ini 无盘符路径、Lang=Chinese |
| B1 | exe 真实启动（临时目录副本，非原 dist） | ✅ PASS | 后台启动 10 秒进程存活，主窗口标题「未打开配置文件 - 7z SFX Builder v2.5.0.5 (Python 版)」，正常终止 |
| B2 | 运行期 ini 不被重建 | ✅ PASS | 运行前后 Settings.ini MD5 均为 CD45673C1F67984C9B66C373E373DB4D，mtime 不变 |
| C1 | 无 ini → 启动 exe → 自动生成默认 ini | ✅ PASS | ini 生成，Lang=Chinese，无盘符 |
| C2 | 已有 ini（含 Marker=KEEP 标记）→ 启动 + WM_CLOSE 优雅关闭 → 标记保留 | ✅ PASS | Marker=KEEP 保留，无盘符（首次误报系测试脚手架正则未匹配 CRLF，已修正复测） |
| C3/C4 | **UTF-8 BOM ini 场景**（Windows 记事本默认编码） | ✅ PASS（复测） | 首测发现 BUG-1；修复后复测（2026-12-11）：BOM ini 正常解析（Lang=English 正确读入），保存后 Marker=KEEP 保留、写回无 BOM UTF-8；无 BOM UTF-8 与 GBK 抽查各通过一次，回退链无影响 |
| D1 | OptionsDialog 默认中文 | ✅ PASS | cmb_lang.currentData()=Chinese（offscreen） |
| D2 | 切 English → options["lang"]=="English" 且弹窗 1 次 | ✅ PASS | 值正确，QMessageBox 计数=1 |
| D3 | 未改变语言不弹窗 | ✅ PASS | 计数=0 |
| D4 | 改变语言弹一次（不重复） | ✅ PASS | 计数=1 |
| D5 | save_main({"lang":"English"}) 写回 ini | ✅ PASS | 文件含 `Lang=English`，无旧值残留，回读一致 |
| D6 | 未知语言值回落中文 | ✅ PASS | lang=French → currentData()=Chinese |
| E1 | 全量回归 `pytest tests/ -q` | ✅ PASS | 42 passed, 17 subtests passed（与基线一致） |
| E2 | CI 布局模拟（仓库复制+workflow 的 3rdParty/Icon/Settings.ini 复制到上级）跑 test_core+test_e2e | ✅ PASS | 15 passed（与基线一致） |
| F1 | build.yml YAML safe_load 语法 | ✅ PASS | 解析成功，9 个 step 齐全 |
| F2 | 触发条件 / runs-on / permissions / zip 路径一致性静态审查 | ✅ PASS | push main+tags v*、pull_request main；windows-latest；contents: write（Release 必需）；Compress-Archive 无 `/*` 语义正确（zip 含顶层目录，A2 实证）；artifact 与 release 文件同名 `7zSFXBuilder-win64.zip` |

## 二、Bug 记录

### BUG-1（已修复）：UTF-8 BOM 的 Settings.ini 解析失败被静默吞掉，关闭窗口时用户配置被整体抹除

- **位置**：`app/settings.py:22-31`（`cp.read(encoding="utf-8")` 对 BOM 文件抛 `MissingSectionHeaderError`，被 `except configparser.Error: pass` 吞掉，cp 变空）+ `ui/main_window.py:551-558`（`closeEvent` 无条件 `settings.save()`，把空 cp 写回）。
- **复现**（两次独立复现，临时目录）：
  1. 用 UTF-8 **带 BOM** 写入 Settings.ini（内容：Lang=English + 自定义键 Marker=KEEP；Windows 记事本 Win10/11 默认即 UTF-8 带 BOM）。
  2. 启动 `7z SFX Builder.exe`——窗口正常打开（用户无感知）。
  3. WM_CLOSE 正常关闭（非强杀）。
  4. 实际结果：Settings.ini 变为 41 字节 `[Main]\r\nXPos=100\r\nYPos=100\r\n\r\n[7-Zip]\r\n`——**用户全部配置丢失**。
- **期望**：BOM ini 应正常解析（读入用 `utf-8-sig`），或解析失败时不得在关闭时覆盖原文件。
- **实际**：解析失败静默回落空配置，closeEvent 用空 cp 覆盖盘上文件。
- **严重级**：中高（真实用户场景：记事本改 ini 是常见操作；且代码已为 ANSI/GBK 做了回退，却漏了最常见的 BOM 分支）。
- **建议修法**：`Settings.__init__` 读取改用 `encoding="utf-8-sig"`（utf-8-sig 可同时兼容带/不带 BOM 的 UTF-8），GBK 回退链保持不变。
- **状态**：**已修复并回归通过（2026-12-11）**。修法：`app/settings.py` 主读取路径 `encoding="utf-8"` → `encoding="utf-8-sig"`（同时兼容带/不带 BOM 的 UTF-8），GBK 回退链未动，save 仍写回无 BOM UTF-8。QA 复测 C3/C4 及无 BOM UTF-8、GBK 抽查均通过，全量 pytest 42 passed 与基线一致。

## 三、测试脚手架问题（已自修，非源码问题）

1. C2 首轮误报：PowerShell `-replace '(?m)^Lang=Chinese$'` 在 CRLF 行尾下 `$` 不匹配（`\r` 阻断），Marker 根本未写入；已改为字节级 `[System.IO.File]::WriteAllText` + `String.Replace` 复测，C2 通过。
2. D 脚本首轮挂起：语言改变后的 `accept()` 会触发真实模态 `QMessageBox.information`，offscreen 下永久阻塞被 SIGTERM；已把 monkeypatch 提前到任何 `accept()` 之前。

## 四、遗留

- 无未解决遗留：BUG-1 已于 2026-12-11 修复并通过回归复测。
- 全部 17 项用例（含 C3/C4 复测）通过；`docs/CI_VERIFICATION.md` 即本报告。
