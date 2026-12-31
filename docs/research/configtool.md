# ConfigTool 研究记录

## 当前复现步骤

在仓库根目录执行。保留 `orig/gs_1.1/ConfigTool.exe`、`orig/gs_1.0/ConfigTool.exe` 和 1.1 随附的 `keyconfig.dat`，校验值见 `orig/checksums.sha256`。应用构建只需两版原件之一，完整 PE 检查使用两版，函数比对与实机对照使用 1.1。

1. 在 `config/project.toml` 核对 Python、MSVC 10.0 RTM、Windows SDK 7.1、DirectX SDK June 2010 与 Boost 1.47.0 beta 1 源码位置。`cl.exe` 为 16.00.30319.01，`link.exe` 为 10.00.30319.01。
2. 将 [微软原始更新包](https://download.microsoft.com/download/8/1/A/81A66B3C-9AC4-4ABF-BFCC-776D142D13EB/VS10-KB2542054-x86.exe) 放在 `downloads/VS10-KB2542054-x86.exe`，无需安装。其 SHA-256 为 `8fdb2183bb7fe46959512b837e0ba9d40ee372b9e6bf281ed962d44a185502cd`。`prepare_vc10_crt.py` 首次离线提取并核验 x86 的 libcmt、libcpmt 及两个配套 PDB，后续构建逐个复核。提取时可在 PATH、项目配置或准备脚本的 `--seven-zip` 参数中指定 7-Zip。`--sdk-crt` 仅供对照。
3. 首次构建自动编译 Boost 的 system 和 filesystem v3。两个静态库及校验清单位于 `build/boost_1_47_0_beta1/lib/`。脚本、核心源文件、路径或静态库内容变化会触发重编。更新外部头文件或替换同路径工具链后单独执行 `tools/build_boost.py` 强制重编。项目不会覆盖 Boost 安装目录下的旧版归档。
4. 首次比对或重建 `build/` 后可用本机 Ghidra 附带的 Capstone 5 离线安装比对依赖。安装包、库、缓存和原件均不入库。

```powershell
$python = 'D:\Programs\Environment\Python\3.14.6\python.exe'
$env:PYTHONUTF8 = '1'
$wheel = 'D:\Programs\Environment\Ghidra\ghidra_12.2_PUBLIC\Ghidra\Debug\Debugger-agent-dbgeng\pypkg\dist\capstone-5.0.6-py3-none-win_amd64.whl'
& $python -m pip install --no-index --no-deps --target build\python $wheel
```

### 正式核验

`--original-boost-path` 只在应用编译期间为现有 Boost 创建临时联接 `C:\home\lib\boost`，需要相应权限。已有同一目录时直接使用，遇到其他同名目录时中止。退出时仅移除本次创建的联接和空父目录。两个静态库在进入联接前按本机源码路径编译。原生链接选项 `/PDBALTPATH` 恢复 CodeView 中的路径，真实调试文件保留在 `build/ConfigTool.pdb`。

```powershell
$python = 'D:\Programs\Environment\Python\3.14.6\python.exe'
$env:PYTHONUTF8 = '1'
& $python -m unittest discover -s tools -p 'test_*.py'
if ($LASTEXITCODE -ne 0) { throw '单元测试失败' }
& $python tools\build_configtool.py --original-boost-path
if ($LASTEXITCODE -ne 0) { throw '原生构建失败' }
& $python tools\match_report.py --check --original-boost-path
if ($LASTEXITCODE -ne 0) { throw '函数或数据检查不通过' }
& $python tools\check_ltcg.py --rdata
if ($LASTEXITCODE -ne 0) { throw '代码段或只读节检查不通过' }
& $python tools\check_configtool_image.py --original-boost-path
if ($LASTEXITCODE -ne 0) { throw 'PE 特征检查不通过' }
& $python tools\check_configtool_shared.py
if ($LASTEXITCODE -ne 0) { throw '共享组件验证失败' }
& $python tools\check_configtool_dialog.py
if ($LASTEXITCODE -ne 0) { throw '实机对照失败' }
& $python tools\compare_exe.py orig\gs_1.1\ConfigTool.exe build\ConfigTool.exe
```

最后一步独立返回 0 才代表完整文件相同，目前返回 1。普通构建完成后会自动打印比对结果，存在字节差异时允许构建本身成功。发现单项退化可用 `tools/match_report.py --diff OnTimer` 等命令定位，`tools/check_ltcg.py --detail --full-text` 列出两侧代码地址。

### 其他构建模式

- 默认直接运行 `tools/build_configtool.py`，使用本机 Boost 头文件路径，无需创建联接。路径长度改变只读节中的字符串和后续地址。配套执行 `tools/match_report.py --check`、`tools/check_ltcg.py --full-text` 和不带路径选项的 `tools/check_configtool_image.py`。
- 首次构建从校验过的原件生成 `build/ConfigTool.res` 和 `build/ConfigTool.manifest`。以后可以执行 `tools/build_configtool.py --cached-resources --original-boost-path`，构建过程只使用已校验的本机资源缓存，不读原版 EXE，也不自动执行比对。该模式同样可以去掉路径选项。缓存缺失或摘要不符会报错。可在原件仍可用时去掉 `--cached-resources` 重新提取。
- 资源和微软运行库缓存经内容验证后，以继承目标目录权限的文件发布。直接从 Windows 私有临时目录移动文件会保留访问限制，可能导致其他构建账户无法复用。

## 判定标准

- `config/configtool_symbols.csv` 中 `track` 行记录原版地址、长度、显示名和重建 MAP 修饰名。函数的当前匹配状态由报告动态计算。查找匿名命名空间时忽略路径哈希，实际文件比较保留该差异。
- `EXACT!` 要求函数长度、掩码位置、所有未掩码字节和已识别的引用一致。按指令解码，仅掩盖 HIGHLOW 地址和跨函数 E8/E9 的 rel32 字段。函数内部跳转偏移保留。已知引用包括被跟踪的直接调用和跳转目标、回调地址及导入槽。对于使用 x86 `jmp [index*4 + 表地址]` 且表紧跟函数体、按 4 字节对齐的情形，按 HIGHLOW 重定位读取表项，比较各分支相对函数起点的偏移和顺序。未知目标、其他间接调用及其他形式的跳转表仍需另行核对。
- `RAW` 表示取出的函数体原始字节相同。重建端取下一 MAP 符号之前的内容，剥离末尾 CC 填充和识别出的跳转表。函数边界仍需人工复核。
- `--check` 逐名检查 `config/configtool_baseline.txt`，新增匹配不能抵消已经验收的函数退化。每行首列是函数名，可用一个制表符追加验收标记。`RAW` 表示两种路径下都要逐字节相同，`RAW-ORIGINAL` 仅在原版路径下追加检查。未标记的函数仍需通过掩码及已知引用检查。报告读取两份 EXE 的 `.rdata`，以唯一的 `boost/exception/detail/exception_ptr.hpp` 完整路径区分口径。正式验收额外指定 `--original-boost-path`，若误用本机路径构建会直接报错。原版路径锁定 33 项原始函数体，本机路径锁定其中的 27 项。
- CSV 的 data 行记录已知全局对象范围，bytes 行额外核对表内容，format 行解析 32 位 DirectInput 描述符、对象和 GUID。数据项单独检查，不计入函数总数。只在完整验证后更新该清单。
- 构建脚本成功代表原生编译、链接和资源嵌入成功。单独运行 `tools/compare_exe.py orig/gs_1.1/ConfigTool.exe build/ConfigTool.exe` 时，返回 0 才代表全文件一致。

## 2026-12-31 当前基线

本节取自 `06935ec` 的一次完整原路径构建。旧轮次的未通过项、函数数目和源码划分只用于解释当时的实验。节内比较覆盖原版节的全部文件字节（含对齐），不能换算成项目完成度。

| 原始文件比较 | 同位相同 | 原版长度 | 重建长度 |
| --- | ---: | ---: | ---: |
| .text | 137,237 | 224,256 | 224,256 |
| .rdata | 37,849 | 40,448 | 40,448 |
| .data | 22,514 | 22,528 | 22,528 |
| .rsrc | 162,816 | 162,816 | 162,816 |
| .reloc | 12,053 | 19,968 | 19,456 |
| 整个文件（含头） | 373,481 | 471,040 | 470,528 |

构建时间、校验值和 CodeView 标识等字段在重复构建中可能变化，表中整文件和只读节原始字节数为单次实测。原件为 1.0 和 1.1 相同的 `ConfigTool.exe`，SHA-256 以项目配置为准。

使用 `--cached-resources --original-boost-path` 再次独立构建，函数报告逐行相同。两次构建之间仅有 7 B 变化，全部位于 PE 时间戳、校验值、调试时间戳和 CodeView 标识的字段范围内。`.text`、`.data`、`.rsrc`、`.reloc` 原始节的 SHA-256 各自一致，`.text` 为 `ecdb27c3012f06c687eee7f2da871e2e0c043a5067091a58eb34b366b104c7b7`。复核只读取文件。

### 检查范围与边界

| 范围 | 通过检查 | 代码长度 | 同址 | 原始内容相同 |
| --- | ---: | ---: | ---: | ---: |
| 明确跟踪的函数 | 78/78 | 见 CSV 各行 | 见 MAP | 33 |
| LTCG 生成区 | 262/262 | 37,657 B | 84 | 90 |
| 余下 MAP 区间 | 1,401/1,401 | 182,521 B | 872 | 788 |

跟踪函数已包含在下面两行的范围内。MAP 区间可能合并别名或包含异常清理片段。区块同址只表示起点相同，原始内容相同也可能出现在不同地址。代码段还包含跳转表、表前对齐与块间间隙。

- `check_ltcg.py` 逐一核对 1,450 个引用字段和 453 个不同目标，检查已知数据成员偏移、直接调用、虚表和识别出的跳转表。`--full-text` 追加的运行库检查按 MAP 切分区间，在原件中搜索全部候选，用双向地址约束、虚表、异常表和区间互斥排除歧义。两侧独立解码，另验 2,405 处 HIGHLOW、5,569 处跨区间直接调用或跳转。全代码段共识别出 449 个虚表槽位。
- `--rdata` 进一步按真实位置检查只读节。SafeSEH 的 140 个入口按已排序 RVA 解析并对照代码映射。135 份 FuncInfo 及其附表覆盖 8,964 B。其余 2,104 B 包括 10 份 ThrowInfo、可捕获类型数组、共享类型记录及 SEH 作用域表等。2,117 处 HIGHLOW 中有 584 处目标地址变化。允许关联异常记录换位、调试时间戳和 PDB GUID、age 变化。该检查不会写入程序。
- `check_configtool_image.py` 要求入口 RVA `0xe6b7`、Rich Header 九项及键值 `0x56ff0f1e`、导入顺序和槽位 127/127、资源 31/31 以及整个资源节一致。原路径模式还核对只读节大小、目录位置及原始导入区。`.data` 只允许两个 Boost 匿名类型的编号不同，原样相同的 RTTI 名称为 90/92。三组 DirectInput 表的 311 项继续单独验证。
- `check_configtool_shared.py` 在临时目录独立链接共享库，检查路径、读写、窗口登记与移除、重复登记、消息和通知分派、文件对话框取消等。`check_configtool_dialog.py` 只操作本次启动的两个程序副本，比较首次运行、随附键位、确认取消、拒绝取消后继续、音量最小和最大、自定义配置、恢复默认八种情形。每种均核对控件、退出码和两个文件的全部字节。未覆盖每一种实体键盘、手柄及驱动状态。

### 第四轮以来的有效变化

1. `8b2815b` 使用独立窗口子类过程、完整命令键和共享输入对象。`192de53` 在 DirectInput 已初始化时提前返回，恢复独立的 142 B 初始化函数，以及主对话框对它的调用。`3fc52b2` 让输入页析构沿用基类的虚声明，恢复 this 的栈传递和两个删除析构入口。原先未通过的七项已全部通过。
2. `221627c` 将配置读写和控件定义放回主编译单元，`ConfigDialog.cpp` 直接参与链接。`DirectInput.cpp`、`FilePath.cpp` 由 `lib.exe /LTCG` 归档为 `Common.lib`，`NativeDialog.cpp`、`NativeWindow.cpp` 归档为 `NativeUI.lib`。由链接器按依赖选入。原版有五个 LTCG 对象，两个静态库的名称和分组仍为工作假设。
3. `9ff97ba` 使用 KB2542054 的静态运行库并复核资源节。`f4d6ad7` 通过共享窗口、文件路径和文件选择接口补足库依赖。Rich Header 的计数、导入名称与槽位顺序全部恢复。配置工具没有调用所有这些方法，部分实现根据库依赖和同版本程序推断。独立测试只能验证当前实现的行为，无法证明原作者使用了相同写法。
4. `6d49f41` 在对话框主编译单元中先包含 `<map>`，使开头连续 30 个区块回到原位。`2f6b70c` 将 Boost 调试符号保存在对象内。对照实验中 `/Z7` 和 `/Zi` 都使 8 个运行库区间回到原位，`.text` 同位相同字节净增 232。保留 `/Z7` 避免依赖外部编译 PDB。该选择符合本机 Boost.Build 的调试符号配置，无法单凭这一现象确定原始编译命令。
5. `06935ec` 在新建共享窗口时通过 `AddWindow` 登记，保留已有登记，并与 `RemoveWindow` 配套。子类化仍按原逻辑覆盖映射。完整验证中另有 57 个运行库区间同址，`LoadConfigFile` 和 `SaveConfigFile` 的函数体原始字节也恢复一致。该共享窗口路径未在配置工具中直接执行。

### 共享头文件中的空串

配置工具在两组 Boost.System 初始化之间，先构造一个空串，再构造主对话框。空串位于 `0x0044722c`，初始化入口为 `0x00437370`。以它占用的 28 B 为范围检查 HIGHLOW 引用，构造时有 1 处，退出时有 5 处，未见读写目录的调用。

同版本主程序里有 132 组相邻的三个 Boost.System 初始化入口，其中 110 组紧接着以相同方式构造空串。它们有 110 个不同的对象地址，都引用同一个空字符串常量，逐个检查也各有 6 处引用。这支持在共享头文件中按编译单元定义内部对象。现将原先称作 `g_baseDirectory` 的对象暂放在 `FileIO.h` 中，使用 `static const std::string s_emptyString("");`。具体头文件、名称和只读限定仍为推断。

移入头文件前后的原路径构建仅有 7 B 构建元数据不同，函数报告和四个非调试节的原始摘要一致。另做的默认构造对照会使代码段缩短 16 B，HIGHLOW 从 5,912 减至 5,910，因此保留显式空串构造。

### 补零区检查

`--full-text` 和 `--rdata` 均检查 `.data` 在内存中额外补零的部分，即 `[0x00447800, 0x0044b0c0)`。MAP 中的 `.bss` 从 `0x00447660` 开始，前面一小段在磁盘对齐范围内，仍按原位置核对。不能用文件偏移去读补零区，否则会读到后一节的资源数据。

- 两种路径下，代码引用均给出 256 个不同目标。其中 63 个落在 24 个已知对象内，覆盖 52 个发生位移的目标。余下 193 个均要求同址。该计数按不同地址统计，同一成员被多次访问只算一次。
- 15 个对象依靠 MAP 定位，另 9 个内部对象依靠对应的成员引用推得基址。两侧分别检查对象完整范围、重叠、成员偏移和所有权。即便地址数字未变，也必须属于同一对象。只读节中随后出现的地址同样受这些范围约束。
- 六个 Boost.System 引用分别来自两组 `posix_category`、`errno_ecat`、`native_ecat` 初始化。原版的写入地址字段依次为 `0x437346`、`0x437356`、`0x437366` 和 `0x437406`、`0x437416`、`0x437426`，每个目标仅见一次引用。另从重建 MAP 确认 `std::num_put<char>::id`、`__debugger_hook_dummy` 和 `___piob` 的对应位置。只有一个引用的内部对象仍缺少独立的第二处基址证据。
- 可用 `tools/check_ltcg.py --full-text --detail` 查看每个已知对象的原版地址、重建地址、长度和名称。合成测试覆盖对象越界、原版与重建对象分别重叠、成员错位、漏引对象、未解释位移和同址错指。


### 仍待解决的差异

- 文件读写类、消息映射、容器与 locale 模板有多处相同函数折叠。当前 `0x0041d7ee` 之后可见两段长度分别为 42 B 和 25 B 的清理函数，它们在原版归入更靠后的实例。`0x00420300–0x0042a700` 中多个大区间约偏移 29 B。`/VERBOSE`、`/VERBOSE:REF`、`/VERBOSE:ICF` 本身可能改变本机链接结果，观察库选择可用 `/VERBOSE:LIB`，正式数据以无诊断开关的构建为准。增加 ICF 迭代次数和多组预编译头均未改善当前结果。
- 主对话框和输入对象比原版分别提前 16 B，路径对象提前 24 B。第一组 Boost 的 `posix_category` 指针也提前 12 B。单独加入 `boost/bind.hpp` 可观察到九个占位对象，但存活的回调类型来自 `std::tr1::bind`。不靠闲置头文件或虚构变量补空间。
- 两种 Boost 错误类别的匿名编号为原版 `51480d9e`、本机 `01aeca34`。用已知头文件目录 `C:\home\lib\boost` 实际编译 `error_code.cpp` 得到 `0536f250`。183 份样本的编号变化与先将路径转小写、对父目录取 Windows 短路径、保留小写长文件名的规律相符。静态库原始构建目录仍未确认。编号属于真实类型数据。
- HIGHLOW 两边各 5,912 项。重定位目录有效长度为原版 `0x30ac`、重建 `0x30a8`，目录之后均为零。节虚拟大小为 `0x4d18` 和 `0x4b06`，对齐后相差 512 B。禁止人为填充、改写记录、调整目标地址或用原版字节替换产物。

## 早期实验档案

以下记录保留每轮当时的结论。后续验证应采用上面的当前基线。

## 2026-12-31 基线复核

交接提交 `f9a2c56` 在旧工具与新工具下均定位 51/52 项，34 项掩码匹配，4 项原始字节一致。52 项原版长度合计 12,101 字节，不能据此推算整文件完成率。

- `CConfigDialog::OnTimer` 从 0x402f00 到 0x403173（不含末端），含最后的 ret 8，共 627 字节。旧值 624 漏了返回指令。
- `CConfigDialog::OnInitDialog` 从 0x4026a0 到 0x402cda，共 1,594 字节。旧值 1,586 截断了安全检查调用并漏掉尾声。
- 此前已校正的 OnPaint 和 FocusNextEdit 长度同步到 CSV，另补入三个缺失的消息处理函数。Ghidra 原始导出留在 build 下。
- 基线 31 个资源的类型、名称、语言与内容逐项一致。资源节的 33 个差异字节均位于数据地址字段，原版对应地址高 0x1000。
- 导入名称集合逐 DLL 一致，顺序有差异。RTTI 类型名不限制长度时两边各 92 个，90 个完全相同。原先 84 项的口径限制了字符串长度。另两项差在 Boost 匿名命名空间哈希，位于 .data，不作为可回填的元数据。

## 2026-12-31 窗口和输入处理

### 同口径对照

| 样本 | 交接源码 f9a2c56 | 第一轮 a36bb50 |
| --- | ---: | ---: |
| 原 52 项掩码及已知引用匹配 | 34 | 41 |
| 扩至 62 项后定位 | 60 | 61 |
| 扩至 62 项后掩码及已知引用匹配 | 41 | 50 |
| 扩至 62 项后原始字节相同 | 5 | 5 |
| EXE 字节数 | 468,992 | 469,504 |
| .text 虚拟大小相对原版 | +192 B | +112 B |
| .text 同位置字节相同 | 4.16% | 3.08% |
| 入口 RVA 相对原版 | −16 B | −112 B |

62 项共 12,475 字节，其中 50 项覆盖 7,817 字节。原版 .text 共 223,850 字节。对交接源码重新构建，并用同一套 62 项规则检查，新增的 9 项均有原版地址和重建符号可供复核。将新基线用于旧产物时，检查按预期失败并列出了这 9 项。

### 证据与实验

1. 对话框和控件统一通过 GetHandle() 访问句柄，OnPaint、CInputDialog::OnMessage、OnHScroll、OnOK、OnClose 的寄存器差异随之消失。将 IsWindow 和 ShowWindow 放回 CNativeWindow::Show 后，OnTabChange 也匹配。OnMouseClick 在扩表后确认匹配。
2. 原版 OnTimer 通过映射表迭代器反复读取控件指针。恢复迭代器、带符号的按键循环和子对话框的手柄选择查询后，配合独立的输入状态查询，627 字节全部通过。对 GetPressedPadInput 的两次调用位于 +0x86、+0x1ea，对 FocusNextEdit 的调用位于 +0x25c。
3. 原版 CInputEdit 构造函数将 0x401f50 绑定给 WM_ERASEBKGND，将 0x401d80 绑定给鼠标消息。由七个自研类型的 RTTI 追到虚表首槽，补全六个此前未跟踪的标量删除析构函数。另补 CNativeDialog 析构及消息转发，共增加十项。CNativeDialog 和 CConfigDialog 的第二槽都指向 0x409af0，函数尾跳至 0x40a120。补回派生类转发后这 9 字节匹配。将空析构写在类定义内，使两个 CNativeDialog 析构入口距原版均差 32 字节。
4. 原版 OnInitDialog 在复选框初始化后才构造 CFileReader。恢复构造位置后，结合窗口封装，对齐率从 67.84% 升至 76.65%。InitDirectInput 仍被内联。增加单参数包装、保存局部窗口句柄均未使其独立。
5. 原版 EnumJoyCallback 在设备创建失败时先弹出指针，成功时将按钮数复制到临时值再入容器。以 int 保存按钮数为暂定方案，配合失败分支在前和空设备入列，函数由 395 B 变为 408 B，对齐率从 60.88% 升至 81.91%。原版长 515 B，设备指针的 push_back 仍需研究。
6. GetPadButtonState 返回 int 时，GetPressedPadInput 多两次零扩展，共多 6 B。改为 unsigned char 可单独匹配 106 B，但第二次调用被内联，OnTimer 变为 781 B。保留前者。尝试将 clear 改为范围 erase 未改善 ReleaseDirectInput，且影响初始化函数。原版释放阶段的 rep movsd 位于运行时会跳过的分支，不能据此断言元素具有自定义析构。
7. /Zi 配合 /DEBUG /INCREMENTAL:NO 及显式 /OPT:REF /OPT:ICF，原生生成 28 B 的调试目录、RSDS 和 PDB。单独启用 /DEBUG 也能生成目录，但改变了 .text 大小。保留组合方案，PDB 仍使用本机路径。Rich Header 五组计数差异尚未消除。

### 第一轮待验证事项

- CInputDialog 析构和两处删除析构的差异有关联。原版从栈上获取 this，当前构建从 ecx 读取，在两个调用点分别少 1 B 和 2 B。优先核查析构的引用以及编译器如何选择调用约定。
- CInputDialog::OnInitDialog 的差异集中在 map 插入调用的参数传递。沿链接后的模板实例及其全部调用点验证。
- 继续核对 DirectInput 初始化与枚举、原始库对象的引入和顺序，以及常量与可写数据的存放位置。任何新的源码假设均须通过现有 50 项回归检查。

## 2026-12-31 第二轮复核

源码提交 `a3e8261`、`a0e1203`，比对器提交 `12d6a6b`。跟踪范围仍为 62 项。两次完整原生构建的函数报告及 .text 原始节 SHA256 相同，整份 EXE 的 SHA256 随构建变化。两版原始 ConfigTool.exe 相同，资源内容逐项相同，127 个导入名称按 DLL 核对一致，排列仍有差异。

| 指标 | 第一轮 | 第二轮 |
| --- | ---: | ---: |
| 定位 / 跟踪 | 61/62 | 61/62 |
| 函数通过检查 | 50 | 53 |
| 通过项覆盖原版函数体 | 7,817 B | 8,774 B |
| 原始函数体相同 | 5 | 5 |
| 代码段虚拟大小相对原版 | +112 B | +80 B |
| 代码段同位置字节相同 | 3.08% | 3.56% |
| 入口 RVA 相对原版 | −112 B | −144 B |
| EXE 大小相对原版 | −1,536 B | −1,536 B |

### 新增三项匹配

- `CNativeWindow::OnMessage` 的 224 B 通过检查。WM_NOTIFY 分支把内层处理表绑定到局部引用，查找通知码及判断末尾均使用该引用。
- `CNativeWindow::WindowProc` 的 372 B 通过检查。失焦条件合并为一个表达式。消息回调可能销毁窗口，因此回调后重新查表，仅在窗口仍登记、消息未处理且存在旧过程时调用旧过程。其余未处理的消息统一交给 DefWindowProcA。只改失焦条件时长度已相同，尾部的执行顺序仍有差异。
- `CheckPadInput` 的 361 B 通过检查。各轴独立返回，四个 POV 方向均先排除低 16 位为 0xFFFF 的情况，再检查角度。函数体后有 16 个跳转表项，首项相对偏移 +0x33，末项 +0x14e，全部一致。比对器的 8 项单元测试覆盖表项换序、重复目标、表指针偏移和跳入指令中间的情况。

### 第二轮结束时尚未匹配的九项

1. `CConfigDialog::OnInitDialog`、`InitDirectInput`、`ReleaseDirectInput`、`EnumJoyCallback`。原版初始化函数在 +0x451 将 80 B 清零，随后分五次复制 16 B，再擦除旧元素并在开头插入。MSVC 10 的 vector::_Assign_n 先复制传入值，再执行 erase 和 insert。采用 assign 及 unsigned char 数量转换，主对话框初始化由 1,691 B 缩至 1,642 B，原版 1,594 B，对齐率 76.65% → 84.12%。聚合初始化虽然对齐率更高，却只调用了 76 B 的清零操作，未采用。原版的初始化和释放都有跳过元素搬移的分支，重建仍会将其消去。设备指针入列改成具名局部变量也未恢复原版内联。禁用链接器引用消除只多出一个无调用者的 139 B 初始化函数，原版为 142 B 且有一次直接调用。
2. `GetPressedPadInput` 仍多两次零扩展，共 6 B。把内部查询返回值改成 unsigned char 虽能使该项单独通过，却导致 OnTimer 第二处调用被内联，627 B 变为 781 B。保留现状。
3. `CInputDialog` 析构和两个对话框的标量删除析构。两版均找到 9 处直接引用，原版从栈取 this，重建从 ecx 取值。改为类内定义、调整全局对象定义位置及头文件顺序均未解决。下一步比较异常清理路径和函数调用约定。
4. `CInputDialog::OnInitDialog` 为 623/624 B。原版 +0x16f、+0x1f5 处调用的树插入函数用 eax 接收节点并 ret 8，重建额外压入节点并 ret 0xc。继续核查模板实例与 CNativeWindow::Subclass 中另一处调用。所有尝试均须保留现有 53 项。

## 2026-12-31 第三轮复核

源码提交 `c9c92ac` 和 `dbf6e10`，比对器提交 `abb4592`。跟踪的 62 项、原版起点与函数长度均未变。七个 DirectInput 符号改用成员函数及静态回调的 MAP 修饰名。定位 61 项，原始函数体相同 5 项。

| 指标 | 第二轮 | 第三轮 |
| --- | ---: | ---: |
| 函数检查通过 | 53 | 55 |
| 通过项覆盖原版函数体 | 8,774 B | 9,620 B |
| .text 虚拟大小相对原版 | +80 B | −256 B |
| .text 同位置字节相同 | 3.56% | 3.18% |
| .rdata 同位置字节相同 | 30.74% | 48.91% |
| .data 同位置字节相同 | 37.77% | 56.26% |
| 入口 RVA 相对原版 | −144 B | −256 B |
| EXE 大小相对原版 | −1,536 B | −2,048 B |

### 输入对象与回调

原版 0x438284 的初始化指针指向 0x4373f0，它注册 0x437850，在退出时跳到 0x4082a0。这个 235 B 的析构函数先调用 0x408420，再按逆序销毁按钮数、手柄状态、手柄名称和设备指针四个容器。结合 0x449ca0、0x449cd0、0x449dd0 三处访问，还原了输入对象、键盘状态和手柄数量的关系。单独的清理守卫加四个全局 vector 会产生五个初始化入口。当前结构只有一个。

- `ReleaseDirectInput` 的 331 B 通过。仅把数据聚合为一个结构时仍为 320 B，改为成员方法后自然生成了原版中跳过元素搬移的分支。保留原版未清空手柄名称容器的行为。
- `EnumJoyCallback` 的 515 B 通过。原版在 DirectInput 对象为空或设备创建失败时返回零，后者先弹出刚加入的设备。成功返回一。此前失败时仍继续枚举。设备指针入列现在自然内联。
- `CConfigDialog::OnInitDialog` 对齐率升至 90.85%，长度 1,706 B，原版 1,594 B。尚未解决 InitDirectInput 被内联的问题。输入对象的析构函数为 191 B，原版 235 B。字符串容器的清理代码在重建中没有内联。该函数未计入这 62 项。

### 数据证据与复现

| 格式 | 原版及重建描述符 | 对象表 | 状态字节数 | 条目数 |
| --- | --- | --- | ---: | ---: |
| c_dfDIJoystick | 0x43863c | 0x442248 | 80 | 44 |
| c_dfDIKeyboard | 0x438844 | 0x442508 | 256 | 256 |
| c_dfDIMouse2 | 0x438a4c | 0x443508 | 20 | 11 |

三张对象表在 .data 里连续占 4,976 B。另从 .rdata 的 0x43863c 起连续 1,256 B 一致。0x438240 起的 22 个初始化槽中，两版同样的 12 个位置非空，重建函数入口统一比原版低 0xf0。其余槽为空。上述同址比较是本轮实测结果，函数检查仍允许正常链接导致的地址变化。

1. 0x438a4c 的格式描述符有 3 个轴和 8 个按钮，释放路径也包含鼠标设备。原版没有直接引用这张表的存活指令。参照键盘分支还原未调用的 InitMouse 后，原生链接自然引入 SDK 的 dilib5.obj，随后裁掉未使用的函数。该方法的具体实现、协作模式及原始命名均属推测，启动流程没有增加鼠标初始化。
2. 在 DirectInput.h 声明 SDK 默认库依赖，去掉命令行重复传入的库。ConfigDialog.cpp 先于 FileIO.cpp，文件类的方法定义移入头文件。根据 .data 中的原始内容，将可写控件 ID 表放回两个键名表之后。三个表逐项一致，实际地址比原版低 0x110。原版的配置读写函数靠近文件类，当前组织仍未恢复这一点。
3. 比对器新增八个数据符号。55 个通过项中共识别 117 处数据引用，其中 75 处指向输入对象，包含成员相对偏移检查。比对器检查表项字段、顺序和 GUID 内容，允许指针随链接移动。旧实验产物即使通过 55 个函数检查，缺少 c_dfDIMouse2 时也会使 --check 返回 1。12 项单元测试均通过。
4. 两次完整构建的 .text SHA256、函数报告和两段 DirectInput 数据校验值一致。原版两个版本的 ConfigTool.exe 相同，重建资源 31/31 内容一致，导入名称 127/127 一致，顺序仍不同。未执行实机输入测试。
5. Rich Header 中 ProdID 131、Build 30729 的对象计数从 2 增至 3，与原版一致。仍有四项计数偏低，ProdID 171、170、147、1 分别少 2、12、4、25。

### 下一轮

- 研究 InitDirectInput、CConfigDialog::OnInitDialog 的内联与 CDirectInput 析构中的字符串容器清理。先检查这些调用点和全局初始化区之间的代码长度差距。
- CInputDialog 析构及两个标量删除析构仍有传参差异。将构造和析构移入类定义可改变函数排列，但未消除这三项差异。CInputDialog::OnInitDialog 仍需核对树插入调用。
- GetPressedPadInput 已回到对话框编译单元。把查询返回类型缩为 unsigned char 仍会破坏 OnTimer，重写扫描循环和按键读取也未同时通过。保持 55 项基线。
