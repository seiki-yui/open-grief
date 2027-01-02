# OpenGrief 交接快照 · 2027-01-02

**当前只做 Milestone 1 的 ConfigTool.exe。整文件仍差 90,680 B，未完成。** 本文供新会话接手，可直接从仓库根目录阅读。正式规则见 [AGENTS.md](AGENTS.md) 与 [逐字节一致计划](docs/逐字节一致计划.md)。详细复现、原件证据和失败实验见 [ConfigTool 研究记录](docs/research/configtool.md)。[交接提示词](docs/Gemini交接提示词.txt)可整段复制。

## 当前阶段

| 任务线 | 阶段 | 停在何处 |
| --- | --- | --- |
| 主线 · 原生字节匹配 | 收敛执行 | 已有稳定构建和逐项基线，下一项成果要经两条路径复现且不丢既有匹配 |
| 运行库、模板和链接布局 | 发散探索 | 两个字符串析构影响 54 段。找到同址反例，尚无通过验收的组合 |
| 窗口表和异常处理 | 校验纠错 | 有恢复五个 FuncInfo 的样本，已核对过结构的样本仍共同丢失 47 段 |
| 预留量、补零区与 Boost 类型名 | 发散探索 | 已能分解差异，缺少可证实的原生工程条件 |
| 正式回归与交接 | 校验纠错 | s290 回归保住已有匹配，整文件比较仍返回 1。交接复查了单测、现有正式产物和中断前的实验，未改 C++ |

三条子线因上一会话额度耗尽而中断。交接时没有运行中的子任务或待接管的临时联接。下文“进行中”表示研究尚未解决。没有排队等待合入的源码补丁。

## 目标

- **主线**用自然、可读的 2010–2011 年代 C++ 和 VC10 原生构建还原两版共用的 `ConfigTool.exe`。最终以 `tools/compare_exe.py` 对原件和验收文件返回 0、大小和 SHA-256 一致为准。返回 1 表示仍有差异，2 表示用法或读取等错误。
- **本轮优先级**找一个能解释多处位移的源码或工程条件。逐项报告新增和丢失的 RAW、同址数、配对差异、各节同位相同字节和整文件差异。工具只服务于真实匹配。
- **以后再做**完成 M1 并验证整文件后再决定合入 `master` 和打 `v0.1-configtool` 标签的时机。主程序 1.1 兼容 1.0、第三方库、Web 移植和联机均未进入本轮。

## 已确认的结论

- `m1/configtool` 是开发分支。此次文档整理前已核实远端为 `7c79ce7`。源码及区间清单最近更新于 `69f0a02`，两者之间还有比对工具、测试与研究记录的改进。用当前分支继续，避免回退到旧提交。最新文档提交号以 Git 为准。
- `69f0a02` 将主对话框类和唯一静态实例合写。对比 `e914938`，原版路径新增 7 个 RAW 区间、本机新增 5 个，原有项均保留。后续通过 `7c79ce7` 和本次交接的研究没有新增正式 RAW。
- 两版原件彼此逐字节相同。s290 原版头文件路径构建和缓存复建各有 380,360 / 471,040 B 同位相同，文件短 512 B。两份重建物仅 4 B 构建元数据互异。旧记录 380,361 B 来自另一轮。固定偏移差异、配对差异与项目完成度不能互换。

| s290 正式口径 | 原版头文件路径及缓存复建 | 本机头文件路径 |
| --- | ---: | ---: |
| 掩码和已知引用通过 | 78 / 78 | 78 / 78 |
| 其中函数体 RAW | 41 | 31 |
| LTCG RAW / 其余 MAP RAW | 101 / 940 | 84 / 788 |
| 合计 RAW / 全部区间 | 1,041 / 1,663 | 872 / 1,663 |
| 同址区间 | 1,149 | 1,149 |
| 配对后不同字节 / 比较长度 | 4,008 / 220,178 | 4,391 / 220,178 |
| .text 同位相同 / 原节长度 | 143,269 / 224,256 | 143,032 / 224,256 |

- 78 个跟踪函数已包含在区间中。两种路径均通过 262 个 LTCG 区块和其余 1,401 个 MAP 区间。RAW 是对应区间自身原始字节相同，允许起点变化。同址只比较起点。原版路径 622 个非 RAW 区间中的差异可由 2,921 个地址字段解释，仍需恢复这些字段。
- 原版路径入口 RVA `0xe6b7`，Rich 九项和键值、127 个导入槽、31 项资源和整个资源节一致。只读节结构通过，2,117 个指针中 411 个目标变化。全图 5,912 个 HIGHLOW 均可对应，1,156 处字段移动、576 处目标变化，可重叠。
- 原版和重建的 `.reloc` 虚拟大小分别为 `0x4d18`、`0x4b18`。有效目录为 `0x30ac`、`0x30a4`，14 页条数不同，奇数页 38 对 34。多出的文件长度差由目录 8 B 和节内留白 504 B 构成。原生链接预留估计为 9,293 对 9,037，实际 HIGHLOW 数相同。
- `.data` 只有 14 B 不同，来自两个 Boost 错误类别的匿名编号，原件 `51480d9e`，重建 `01aeca34`。`.bss` 相关 256 个引用目标中还有 7 个偏移，窗口表标志晚 24 B，相关 Boost 异常对象和标志提前 4 B。
- 在未折叠顺序可比这一前提下，原序最长 1,652 段，至多 1,584 段与当前共用位置，至少 68 段需换位。原件没有配套 PDB，候选来源属于推断。顺序证据见 [ICF 联合核对](docs/research/configtool.md#同时满足两套顺序的折叠位置69f0a02)。

## 已否决的方案（附原因）

以下结论只适用于已测条件。重试时要给出新证据或新变量。

- **只恢复长度、入口或局部 RAW**。已有重现文件头和节大小的样本仍丢 9 个已验收函数。不能用净增掩盖逐名退化。临时路径有时自身只匹配 1,040、1,039 或 871 段，先与同目录对照比较，再回正式路径验收。
- **根据详细链接日志断言正常折叠结果**。`/VERBOSE`、`/VERBOSE:REF`、`/VERBOSE:ICF` 会改变保留位置。正式验收无这些开关。`/VERBOSE:LIB` 可用于独立对照。`/OPT:NOICF`、`/OPT:NOREF` 仅作诊断。MAP 同址首名无法唯一确认实际保留者。
- **改用 Boost 正式版或只改头文件路径解决匿名编号**。1.47.0 beta 1 的异常行号和 Filesystem 行为有双重证据。即使按已知作者头目录编译 `error_code.cpp` 也只得到 `0536f250`。仅从 Filesystem 头引入 System 实现又缺少已匹配的 `throws` 初始化。
- **用 Thread 或 Future 补预留**。增加 203 项，却增加 2 个 Rich 导入对象并改变 26 个 IAT 槽位。普通库现有成员及同名选择在限定条件下的增量上界为 109，不能解释全部 256。提取设置方法的 53 组对照中，4 组保住全部 RAW，但在 `0x290` 各多出 1 B 差异。
- **仅把 SubclassProc 放到类内**。同目录新增 21 段、失去 4 段。恢复普通异常析构 13 段且通过结构检查的 10 份原路径样本全部失去 `SubclassProc`。单独移动控件回调、追加无独立证据的重载、重复跑窗口表 erase 矩阵都没有可合入结果。
- **把简化的链接排序推断当成原工程事实**。去掉 RTTI 和虚析构的小样本可解释 320 组，换成完整运行库后 432 组仍错 51。不要为让模型成立而修改工具链或操纵布局。

## 进度

### ✅ 已完成并验证

| 文件或目录 | 当前作用 |
| --- | --- |
| `src/config_tool/ConfigDialog.cpp` | 主类、静态实例、回调注册、全局设置、键名与控件表、WinMain。唯一直接链接的工程对象 |
| `ConfigData.h`、`FileIO.h` | 4 B 长度和 60 B 配置载荷、文件读写。字符串 Open 和 Close 分别在各自类后定义 |
| `InputDialog.h`、`InputEdit.h`、`InputState.h` | 两个输入页、27 个绑定控件、按键编辑与手柄状态查询。随主单元编译 |
| `DirectInput.cpp`、`DirectInput.h` | 键盘、鼠标、手柄与枚举。对象归入 `Common.lib` |
| `FilePath.cpp`、`FilePath.h` | 模块路径、文件辅助和 Boost.Filesystem 依赖。对象归入 `Common.lib` |
| `NativeDialog.cpp`、`NativeDialog.h` | 对话框创建、登记和消息过程。对象归入 `NativeUI.lib` |
| `NativeWindow.cpp`、`NativeWindow.h` | 窗口登记、分派和子类化。对象归入 `NativeUI.lib` |
| `config/project.toml`、`orig/checksums.sha256` | 路径、输入摘要、资源摘要和两版原件校验值 |
| `config/configtool_symbols.csv`、`config/configtool_baseline.txt`、`config/configtool_regions.csv` | 符号与数据定义、78 个跟踪项、按地址排序的 1,663 个区间及两种路径的 RAW 验收列 |
| `tools/`、`tools/tests/` | 原生构建、PE 解析、归档、比较、共享接口和实机测试。各脚本职责见 AGENTS.md 第 8.2 节 |
| `docs/research/configtool.md` | 可公开复现的构建和比较步骤、已验证数据、失败实验和最新三条线索。末尾早期档案按当时代码解释 |

上表中省略目录的 C++ 文件均在 `src/config_tool/` 下。五个 LTCG 对象有 Rich 证据，共享库分组和部分未存活接口仍是工程推断。

### 🔧 进行中，按收益分线接续

| 方向和已核实事实 | 本机已有材料 | 建议下一步和验收条件 |
| --- | --- | --- |
| A · `004094f0 → 00409410`，提前 224 B，影响 28 段 49 B。`GetGamepadName` 头内定义恢复 25 段，却多出 `00401380`，入口变为 `e6c7` | `map_layout/pivot/R13.md`、`map_layout/wide_string/`，两张 `build19_restore*.csv`，共 21 套双链接样本 | 主查提前 224 B 的 44 段共同边界。保持输入访问器的原有归属，跟踪上游模板。先保入口与 LTCG 边界，再查剩下三处晚 45 B 的调用方。日志 N 表示 `__Wcrtomb` 位移 |
| B · `0041efce → 0041f05f`，晚 145 B，影响 26 段 37 B。`qp277/style4` 使目标同址，调用方全移，且 `0043c268` 只读记录失败 | `reloc_model/tail25/model25.py`、`integration/samples/qp277/`、`map_layout/six_groups/` | 先验证 `time_get::_Init` 的保留来源和 26 个调用方的相对位移，再决定是否重测旧 `i64t`、`i64d` 文件接口。组合数及必换组数没有完整落盘证据 |
| C · `00436b30`、`00436b82`、`00436bab`、`00436bd8`、`00436c00` 的 FuncInfo 统一提前 52 B | `bss_eh/func24/strict.csv`、`paired.csv`、`contributions.csv`，以及 `integration/samples/eq284/` | 分别验证 96 B 复制记录时点和 44 B 析构代表。先以 `OnHScroll`、两个错误类别的 `message` 为退化筛选项，再查完整 RAW。没有新触发依据时暂停该方向 |

表中路径基于本机 `build/swarm/`。A 和 B 可独立先行。若 A 和 C 同时修改窗口模板，由主智能体收拢成一条线。其余待查目标有 `0040dc7a` 的 13 段、`004042d0` 的 11 段、`00409ea0` 的 7 段。它们是当前构建中受同一目标位移影响的区间数，不能直接当作可新增的 RAW。详细证据见[交接时复核的三条线索](docs/research/configtool.md#交接时复核的三条线索)。

### ⏳ 待办

- 接手后先运行下面的只读核对。已有正式产物齐全时不必先重编。记录分支、未提交文件、结构和逐项 RAW，核对现有报告后再启动新批次。
- 找到具有实际字节收益、没有逐项退化的候选后，主智能体在正式目录复核两种路径和缓存复建，运行单测、共享接口和实机对照。通过后再更新确有新增的基线列及研究记录。检查完整 EXE、审阅 Git 差异、提交、推送并核实远端。
- 只有全文件一致才进入里程碑验收。保留原生输出及复现方法，区分自然一致和允许的非确定性元数据处理。

## 关键约束

- 全程简体中文。保留原版缺陷和旧式 C++ 习惯，包括 `Delele` 拼写、`Unsubclass` 复制窗口表等。禁止改写编译器、链接器、OBJ 或程序主体，禁止控制地址、函数或数据排列、自行重定位、注入字节、汇编代替、虚假填充、无意义计算、强制内联或单函数特殊优化。仅允许在保留原生结果后，按计划对副本处理时间戳、PDB 标识等非确定性元数据及相关校验。已实证混入构建机名称（`GetComputerNameW`）的 `?A0x` 匿名命名空间编号（`.data` 14 B）经用户确认可归入此类；节大小、其他数据与程序主体仍不属于此类。
- 所有开发工具放在 `D:\Programs\Environment\`，保持 `D:\Programs\` 一级目录原状。C++ 源码为 UTF-8 BOM 和单 CRLF。PowerShell 5.1 每步检查 `$LASTEXITCODE`，不用双与号、双竖线或 POSIX 命令串联。
- 用户要求有能力时显式启动 2～3 个独立子智能体，主智能体唯一负责最终集成、回归和 Git。每条线使用独立源码、构建输出、临时目录、库和可写缓存。使用同一绝对路径依次编译对照、候选、恢复对照。联合实验先评估依赖，重复操作脚本化。不能并行时明确说明并串行推进。
- 一次只由主智能体管理 `C:\home\lib\boost` 临时联接。不要删除已有目录或让多个进程争用。自动化记录至少含假设、对照、命令、源码差异、结果、退化和证据路径。连续无收益时换假设。平时简报，每小时一次综合报告。遇到暂停或断电指令先安全收尾。
- 用户已授权自行决定常规推送。只暂存明确的工程文件，提交说明用中文。核实 `origin` 和开发分支，普通推送，不强推，不覆盖用户改动。原件、下载包、参考工程、构建产物和会话档案不得提交或上传。禁止照搬外部静态重编译代码。原版游戏目录和用户配置不作为测试输出目录。
- 本机历史在 `archive/conversations/2026-12-31-gemini-claude/`，只读已提取的 `dialogue.txt` 或 `transcript_full.txt`，不要直接阅读 `transcript_full.jsonl`。勿清理本地档案或整个 `build/`。用户的 `docs/对话迁移格式.txt` 是本机模板，公开仓库无需此文件即可接手。

## 具体信息

- **交接文件分工**　`README.md` 面向项目读者，`AGENTS.md` 保存工程规则和环境，本文用于快速恢复上下文，`docs/research/configtool.md` 保存完整证据，`docs/Gemini交接提示词.txt` 可直接粘贴。后续更新成绩时同时核对这些文件和仓库清单。
- 根目录 `D:\Administrator\Desktop\26-12-28 OpenGrief`。远端 `https://github.com/seiki-yui/open-grief.git`。若确认本地代理导致失败，可在单条 Git 命令增加 `-c http.https://github.com.proxy=`，不要改全局配置。
- `orig/gs_1.1/ConfigTool.exe` 与 `orig/gs_1.0/ConfigTool.exe` 各 471,040 B，SHA-256 为 `7d4a6d012e4112ebb072ce9ae6cbe1021c553fd692cd7c6bbc0fbbe30b0c91d6`。实机验证另用 1.1 的 `keyconfig.dat`。原版路径正式构建的整个原始 `.text` 节含对齐 SHA-256 为 `b910975266ca2f0767792444067cbfbd06294e6c28bbd954736756c52189ab0e`。
- MSVC 10 RTM x86 `16.00.30319.01`、Linker `10.00.30319.01`、KB2542054 静态 CRT、SDK 7.1、DirectX June 2010、Boost 1.47.0 beta 1、Python 3.14.6、Capstone 5。应用 `/MT /O2 /arch:SSE2 /fp:fast /Oi /Oy- /GL /Zi /Gy /GR /EHsc /GS /W3`，链接 `/LTCG /DEBUG /INCREMENTAL:NO /OPT:REF /OPT:ICF`，Boost 库用 `/EHs /Z7`。完整参数见 `tools/build_configtool.py` 和 `tools/build_boost.py`，路径见 `config/project.toml`。
- `build/r4/formal_s290local`、`formal_s290orig`、`formal_s290cache` 各有同次的 `ConfigTool.exe`、`ConfigTool.map`、`ConfigTool.pdb` 和 `compile.txt`、`match.txt`、`code.txt`、`image.txt`、`compare.txt`。当前 `build/ConfigTool.exe` 与 s290 缓存复建一致。新构建会覆盖主输出，须先保留对应快照。新克隆没有这些历史文件，按[离线准备和正式构建](docs/research/configtool.md#当前复现步骤)自行复建即可。

### 首次接手先做只读核对

以下命令在原工作区、现有原版路径构建下执行。若当前文件来自本机路径，按下节改用本机检查。先确认现状，不要因缺少旧实验目录而覆盖已有文件。

```powershell
Set-Location -LiteralPath 'D:\Administrator\Desktop\26-12-28 OpenGrief'
git -c core.quotePath=false status --short --branch
git log -5 --oneline
git log -1 --oneline -- src/config_tool config/configtool_regions.csv
$python = 'D:\Programs\Environment\Python\3.14.6\python.exe'
$env:PYTHONUTF8 = '1'
& $python -B -m unittest discover -s tools -p 'test_*.py'
if ($LASTEXITCODE -ne 0) { throw '单测失败' }
& $python -B tools/match_report.py --check --original-boost-path
if ($LASTEXITCODE -ne 0) { throw '检查路径模式、跟踪函数和数据' }
& $python -B tools/check_ltcg.py --rdata --check-raw
if ($LASTEXITCODE -ne 0) { throw '检查代码、只读节、重定位和 RAW' }
& $python -B tools/check_configtool_image.py --original-boost-path
if ($LASTEXITCODE -ne 0) { throw '映像检查失败' }
& $python -B tools/compare_exe.py orig/gs_1.1/ConfigTool.exe build/ConfigTool.exe
if ($LASTEXITCODE -eq 1) { Write-Output '当前基线仍有差异，M1 未完成' }
elseif ($LASTEXITCODE -ne 0) { throw '整文件比较未能执行' }
```

### 正式验证和历史检索

1. 默认执行 `tools/build_configtool.py`，搭配 `match_report.py --check`、`check_ltcg.py --check-raw` 和 `check_configtool_image.py`。原版路径用 `build_configtool.py --original-boost-path`，缓存复建再加 `--cached-resources`，两次各执行上面的原版路径检查。`--cached-resources` 只在构建阶段脱离原件，正式比较仍需要原件。每次构建都保存同批文件和报告。
2. `check_ltcg.py --check-against DIR` 比较同路径模式的上次 EXE 和 MAP，可与 `--check-raw` 合用。`--layout --detail` 查位移，`--icf` 在相同对象上临时重链。最后运行 `tools/check_configtool_shared.py` 与 `tools/check_configtool_dialog.py`。确认游戏和配置工具未运行时可给后者加 `--single-instance`，一次覆盖默认 25 组和单实例 1 组，不要关闭用户进程。
3. 本机 `build/swarm/integration/research.sqlite` 在交接时索引了 153 批 r4 历史记录 15,788 条、28 批集成记录 789 条。数字包含重复对照。`catalog.py` 只索引实验数据与研究日志。附加 `--refresh` 会写本地索引，先完成实验再刷新。历史脚本可能使用旧路径、固定目录或旧源码，阅读后再决定是否复用，勿原地覆盖已有批次。

```powershell
& $python -B build/swarm/integration/catalog.py --find handover306
& $python -B build/swarm/integration/catalog.py --batch integration/refresh305
& $python -B build/swarm/integration/catalog.py --show verify304
& $python -B build/swarm/integration/handover306.py
```

- `handover306.py` 核对中断时的 42 个代码摘要、五项异常表统计和两个结构反例。`verify304.py` 复核上一轮的回调与 Future。两者都依赖本机存档。另有 `map_layout/six_groups/R18.md`、`bss_eh/sub23/README.md`、`reloc_model/future24/result.md` 可查上轮完整研究。
- 转交之后的第一份汇报请给出分支和源码版本、实际复现结果、接手的方向、各方向不再重复的实验及验收条件。明确区分已有事实、尚待验证的解释和本轮真正新增的结果。
