# 7z SFX Builder（Python 版）QA 独立验证报告

- 验证人：严过关（software-qa-engineer）
- 日期：2026-12-10
- 环境：Windows / Python 3.12.16 / PySide6 6.12.1 / 7-Zip 26.06 / 3rdParty 原样
- 测试脚本：`7zSFXBuilderPy/tests/test_core.py`、`test_e2e.py`、`test_ui_offscreen.py`（均可复跑）
- 结论：**未通过（第 1 轮）**。共 19 个验证点，15 通过 / 4 失败，失败项全部对应 5 个源码 Bug（已按智能路由上报，等修复后第 2 轮回归）。

## 一、核心模块单元测试（tests/test_core.py，10 用例）

| 编号 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| C1 | build_config↔parse_config 全字段往返（Run 前缀 fm20:/hidcon:/nowait:/ExecuteFile、Delete 引号、Shortcut 10 列、SetEnvironment、多行 BeginPrompt、版本信息 12 字段、压缩参数） | ✅ PASS | 逐字段断言一致；二次往返 run/delete/shortcut/version 稳定 |
| C2 | GUIFlags「64」空格占位特例（含 64→占位；无 64 无 128→清空；含 128→ExtractPathText 占位保留，与 au3:1489-1498 一致） | ✅ PASS | `BeginPrompt=" "` / 清空行为均符合原版 |
| C3 | 生成行顺序与原版 _Update 对照（au3:1614） | ❌ FAIL | **Bug#1**：Py 版 GUIMode/GUIFlags 紧跟 Title、Run/Delete/Shortcut/VNS 插在对话框文本前；原版为 SetEnvironment→InstallPath→Title→BeginPrompt…→GUIMode→…→标题→Run→Delete→Shortcut→VNS |
| C4 | OverwriteMode=1+skip_locked | ⚠️ 按任务书 PASS | Py 版生成 `"18"`（任务书验收值）；但原版 au3:1448-1450 生成 `"1+8"`，作为 **Bug#2** 上报（模块按文档语法解析 "1+8"，"18" 行为未定义） |
| C5 | GUIFlags 三格式解析（"G2+4+16M8"/纯数字/档案往返） | ✅ PASS | 字符串原样往返一致 |
| C6 | GUIFlags 档案 Py 自身 save/load 往返 | ❌ FAIL | **Bug#3**：save_gmflags(["A","B"]) 后 load 只回 ["B"]（save 拆 GuiFlags/GuiFlags_2 两节，load 漏读 GuiFlags 节） |
| C7 | 真实 Settings.ini（GBK）读取：MRU 5 条、预置 2 条、中文不乱码、Main/7-Zip 键 | ✅ PASS | 含中文字符的 MRU 条目、Name123/Name333 均正确（隐私脱敏） |
| C8 | 真实 ini GUIFlags 档案读取（原版 [GuiFlags] 节 2 个档案） | ❌ FAIL | **Bug#3** 佐证：load_gmflags() 只返回 1 条（fallback 仅读 key "1"）；原版 _Load_GMFlags（au3:3071-3080）遍历全节 |
| C9 | 回写副本后原版可读、编码保持 GB18030、无 BOM | ✅ PASS | 副本重读 MRU/预置/Main 全对，`raw.decode("gb18030")` 成功 |
| C10 | win_resources：模块副本上 update_icon + update_versioninfo | ❌ ERROR | **Bug#4**：_parse_ico（win_resources.py:121）要求头 4 字节为全 0，而合法 ICO 头为 `00 00 01 00`（真实 Icon/icon.ico hexdump 证实）→ update_icon 对一切合法 .ico 必然抛异常。修复前后续断言（MZ/大小/资源枚举）未执行 |

## 二、真实 SFX 端到端构建（tests/test_e2e.py，5 用例）

| 编号 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| E1 | 直接打包 2 文件（1 个中文名）构建 | ❌ FAIL | **Bug#5**：MakeSFXError("arc_fail")。sfx_maker.py:120 以 `@"list.lst"` 传参，Python subprocess 下引号字面传入，7z 26.06 rc=7；最小对照 `@path` → rc=0。原版 au3:3691 单字符串命令行被 Windows 解析剥引号故可用 |
| E2 | exe 存在且 MZ 头有效 | ✅ PASS | 绕开 Bug#5 走现成压缩包路径（arc_type=1）验证全管线 |
| E3 | exe 头部 = 7zsd_LZMA2.sfx 模块字节前缀 | ✅ PASS | `data.startswith(mod)` 成立 |
| E4 | 尾部配置段（头/尾标记、InstallPath 双反斜杠、GUIMode、FinishMessage 中文、hidcon 前缀） | ✅ PASS | UTF-8 BOM + CRLF，各键值逐一命中 |
| E5 | `7z l` 识别内容（含中文名）+ `7z t` 完整性 | ✅ PASS | 列出 测试文档.txt/file_a.txt；Everything is Ok |

## 三、UI 冒烟（进程级 + 离屏，tests/test_ui_offscreen.py，9 检查点）

| 编号 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| U1 | `python main.py` 后台启动进程存活 | ✅ PASS | offscreen 模式运行 63 秒无崩溃、无 stderr |
| U2 | MainWindow 创建，9 标签页 | ✅ PASS | tabwidget.count()==9 |
| U3 | 逐 tab setCurrentIndex + collect_all | ✅ PASS | 无异常 |
| U4 | 修改 install_path → 输出页联动 | ✅ PASS | 输出含 `InstallPath="C:\\QA_Install_Path"`，dirty 置位 |
| U5 | 真实 Settings.ini 预置往返（load_presets→project→apply_all→输出页） | ✅ PASS | 2 个预置读出，Title/BeginPrompt/FinishMessage 进输出 |
| U6 | MRU 5 条（含中文路径） | ✅ PASS | 无乱码 |
| U7 | TR.set_lang("en") 关键键英文 | ✅ PASS | Main / Create SFX / Output |
| U8 | TR.set_lang("zh") 回中文 | ✅ PASS | 主菜单 / 生成自解压文件 |
| U9 | 离屏脚本退出码 0 | ✅ PASS | 9/9 检查点通过 |

## 四、源码 Bug 清单（智能路由：已转 team-lead → 工程师寇豆码）

| Bug | 严重度 | 位置 | 要点 |
|---|---|---|---|
| #1 生成配置行顺序与原版不一致 | 中 | `app/config_builder.py:198-324` | 拼接顺序应为 au3:1614 的 $uENV&$uInstPath&Title&$uDLG&$uGM&$uGF&$uMF&$uOM&$uSelfDel&$uTT[0]&$uEXC&$uRUN&$uDEL&$uSHC&$uVNS |
| #2 OverwriteMode 写 "18"，原版 "1+8" | 高 | `app/config_builder.py:260` | au3:1448-1450；"18" 对原版模块行为未定义 |
| #3 GUIFlags 档案读写丢数据 | 中 | `app/settings.py:135-153` | 应像原版一样在单节 [GuiFlags] 用 1..N 键存取（au3:3071-3089），当前 save 拆节、load 只读部分节 |
| #4 _parse_ico 头校验错误，换图标 100% 失败 | 高 | `app/win_resources.py:121` | 应校验 reserved==0 且 type==1（头 4 字节 `00 00 01 00`）；异常被 sfx_maker.py:147 吞掉只报 icon_fail |
| #5 `@"list.lst"` 传参形式致打包构建必然失败 | 高 | `app/sfx_maker.py:120` | 改为 `'@' + lst`；subprocess 会自动处理空格路径 |

测试脚本侧修正 2 处（QA 自改，非源码问题）：ExecuteFile 解析后置列表首位属合理设计（对应原版 $uEXC 在前），改按 param 断言；GUIFlags 含 128 时 ExtractPathText 占位保留与 au3:1494-1495 一致，修正测试预期。

## 五、遗留问题与第 2 轮计划

- 遗留：上述 5 个源码 Bug 均未修复。Task #4 保持 in_progress。
- 第 2 轮：工程师修复后复跑 `test_core.py` / `test_e2e.py` 回归，重点回归 C1/C3/C4/C6/C8/C10/E1；`test_ui_offscreen.py` 不受影响已全过。
- 通过率：核心 6/10、E2E 4/5（E1 为 Bug 证据用例）、UI 9/9；合计 15/19 失败→Bug#1-5。
