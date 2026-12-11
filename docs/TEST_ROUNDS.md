# 7z SFX Builder（Python 版）多轮测试报告（Task #6）

- 验证人：严过关（software-qa-engineer）
- 日期：2026-12-10
- 前置：工程师寇豆码修复 Bug#1~7 + 结构审查 P0-1/P0-2 + A/B/C 批次后开跑
- 结论：**4 轮全部通过（51 个验证点，0 失败，无遗留源码 Bug）**

| 轮次 | 脚本 | 用例数 | 通过 | 失败 |
|---|---|---|---|---|
| 第 1 轮 · 修复回归 | tests/test_core.py + test_e2e.py + test_ui_offscreen.py | 24 | 24 | 0 |
| 第 2 轮 · 白盒 | tests/test_round2_whitebox.py | 16 | 16 | 0 |
| 第 3 轮 · 黑盒 | tests/test_round3_blackbox.py | 8 | 8 | 0 |
| 第 4 轮 · 稳定性 | tests/test_round4_stability.py | 3 | 3 | 0 |

## 第 1 轮 · 修复回归（24/24）

| 用例 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| C1~C10 | test_core.py 10 用例（往返/占位/顺序/OverwriteMode/GUIFlags 格式与档案/真实 ini/MRU/回写/资源） | ✅ 10/10 | 全部 OK |
| E1~E5 | test_e2e.py 5 用例（**直接打包文件构建**/结构/模块字节前缀/配置段/7z l+t） | ✅ 5/5 | E1 独立复核：真实 7z.exe（非 monkeypatch）arc_type=2 分支，日志 prepare→create_arc→**arc_ok**→icon→build→done，含中文名 2 文件，7z t Everything is Ok。Bug#5 `"@"+lst` 修复确认有效 |
| U1~U9 | test_ui_offscreen.py 9 检查点 | ✅ 9/9 | 9 标签页装配/collect_all/输出联动/预置往返/MRU/语言切换全过 |

Bug#1~7 全部关闭：行顺序 30 键与 au3:1614 逐项一致；`OverwriteMode="1+8"`（0+8→"8"、2+8→"2+8"）；GUIFlags 双档案往返；ICO 头 `00 00 01 00` 合法解析后 RT_GROUP_ICON/RT_VERSION 枚举成功且 UTF-16LE 版本字符串写入确认。

智能路由判定：
- 工程师所称「test_core ctypes 句柄截断属测试侧」——**独立验证属实**。根因是测试自建 `ctypes.WinDLL` 未设原型；测试已改为显式 `LoadLibraryExW.restype=c_void_p` 等完整原型，修复后 10/10 通过，且源码已同步加固原型（engineer 复核 enum=[(101,0)]/(1,0)、FindResourceW size=480 与我方结果一致）。
- 工程师所称「direct_build 沙箱拦截」——**不成立**，真实 7z.exe 子进程正常执行，用例通过。
- 测试侧修正 2 处（自行修复）：ctypes 原型、OverwriteMode 断言更新为 "1+8"。

## 第 2 轮 · 白盒（16/16）

| 类别 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| 分支覆盖 | GUIFlags 64/128 占位 6 组合矩阵、temp_mode×install_path 3 分支、vns 0/1/2/5、bpt/xdw/xpw 含 0 与 99999、OverwriteMode 0/1/2×(±8) 全 6 组合、附加行勾选/空值/Store 分支 | ✅ | 每分支输出与原版语义一致 |
| 异常路径 | AST 扫描 MakeSFXError 全部 10 个 raise 键（sfx_maker.py:77~221）全部在 ERROR_TEXT/TR 映射；external_config_missing、ext_cfg_invalid（合法/非法外部配置各一）、sfx_name_bad×2、sfxmod_missing、sfxmod_bad×2、no_archive、no_7z、arc_fail（假 7z exe）逐一真实触发；MakeSFXError.message 属性可用 | ✅ | 无遗漏键、无 AttributeError |
| 边界值 | 空工程、10KB 多行 BeginPrompt/FinishMessage 往返、引号/反斜杠/中文/emoji 标题与运行条目往返、数值 0/-1/65536（非法值不落盘） | ✅ | 往返一致 |
| 静态分析 | compileall 全部 .py；app/ui 全模块导入；TR() 字面量 133 键 ⊆ zh(256)=en(256)，无缺失键 | ✅ | zh/en 语言包键集相等 |

智能路由判定：无源码问题；测试侧修正 2 处（特殊字符用例属性名、no_7z/arc_fail 触发需绕过前置校验，属测试构造问题）。

## 第 3 轮 · 黑盒（8/8）

| 场景 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| S1 | 全新配置→UI 操作（静默安装/路径/标题/一条 hidcon RunProgram）→QThread 生成 exe→7z l/t→重新打开该 SFX 读回字段 | ✅ | InstallPath/GUIMode=2/Title/RunProgram 全部读回一致 |
| S2 | 真实 ini 预置→管理器「应用」→保存→重开 | ✅ | 10 个预置字段逐一致 |
| S3 | 运行/删除/快捷方式/环境四列表页真实按钮增删改上移下移 | ✅ | 表格行数与数据同步正确 |
| S4 | 全部 12 类对话框实例化+关闭不崩 | ✅ | About/Options/Preset/GuiFlags/SfxOptions/Version/Run×2/Delete/Shortcut/Env/Prefix |
| S5 | 外部配置文件构建 | ✅ | 7z l/t 通过，外部 Title/BeginPrompt 落盘 |
| S6 | 压缩选项对话框 + Store 等级构建 | ✅ | 7z t 通过 |
| S7 | 语言切换 zh↔en + 重建 MainWindow | ✅ | tabText Main/SFX File/主菜单，标题 "(Python Edition)" |
| S8 | GUIFlags 档案副本 ini 真实保存/加载 | ✅ | 2 档案往返一致 |

智能路由判定：无源码问题；测试侧修正 3 处（dirty 模态确认阻塞、PRESET_MAP 从模块级导入、apply_all 时序）。

## 第 4 轮 · 稳定性（3/3）

| 项 | 内容 | 结果 | 证据摘要 |
|---|---|---|---|
| R4-1 | 连续 3 次重复构建 | ✅ | 大小一致（147343×3）、模块字节前缀一致、FinishMessage 逐次正确 |
| R4-2 | 5 模块批量构建（LZMA/LZMA2/All/LZMA2_x64/All_x64） | ✅ | 142726~197513 字节，全部 7z t 通过 |
| R4-3 | BuildWorker 完成/失败信号、运行中 reject 守卫、完成后可关闭 | ✅ | fail 键=no_archive；运行中 reject 被守卫拦截 |

智能路由判定：全部通过，无遗留。

## 附注

- 曾发生真实 Settings.ini MRU 被诊断脚本误写的事故，已按原 gb18030 编码精确恢复（脚本留档 tests/_restore_mru.py），并已核实恢复后原 5 条与修复前一致。
- 本轮所有写操作均针对临时目录/副本 ini，真实 Settings.ini 与 3rdParty 未再改动。
