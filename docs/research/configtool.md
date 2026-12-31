# ConfigTool 研究记录

## 本机复现

下列命令在仓库根目录执行。脚本使用 Python 3.14、项目配置中的 MSVC 2010、两套 SDK 及已编译的 Boost 1.47.0 beta 1。原版文件校验值见 `orig/checksums.sha256`。

编译器和链接器仍为 MSVC 10.0 RTM。标准构建使用微软 KB2542054 附带的 x86 静态运行库与调试符号。将 [微软原始更新包](https://download.microsoft.com/download/8/1/A/81A66B3C-9AC4-4ABF-BFCC-776D142D13EB/VS10-KB2542054-x86.exe) 保存为 `downloads/VS10-KB2542054-x86.exe`，无需安装。安装包的 SHA-256 为 `8fdb2183bb7fe46959512b837e0ba9d40ee372b9e6bf281ed962d44a185502cd`。

`tools/build_configtool.py` 首次运行时会调用 `tools/prepare_vc10_crt.py` 校验并离线提取到 `build/vc10-kb2542054/lib/`，复用时逐个核对两个 LIB 和两个 PDB。提取需要 7-Zip，可经 PATH、`config/project.toml` 或单独执行准备脚本时的 `--seven-zip` 指定。旧版 SDK 库保留，使用 `--sdk-crt` 可做对照构建。更新包和提取文件均不入库。

复现原版头文件路径时使用 `tools/build_configtool.py --original-boost-path`。此选项在编译期间为现有 Boost 临时创建 `C:\home\lib\boost` 目录联接，需有创建权限。已有同一目录时直接使用，遇到其他同名目录即中止。退出时仅移除本次创建的联接及空父目录。默认命令直接使用本机路径。两者均保留实际调试文件 `build/ConfigTool.pdb`，通过原生链接选项 `/PDBALTPATH` 将原版的 PDB 路径写入 CodeView。

比较函数需要 Capstone 5。清空 build 后，可从本机 Ghidra 安装目录离线恢复，仅写入忽略目录。

```powershell
$python = 'D:\Programs\Environment\Python\3.14.6\python.exe'
$wheel = 'D:\Programs\Environment\Ghidra\ghidra_12.2_PUBLIC\Ghidra\Debug\Debugger-agent-dbgeng\pypkg\dist\capstone-5.0.6-py3-none-win_amd64.whl'
& $python -m pip install --no-index --no-deps --target build\python $wheel
```

每轮验证时依次执行以下命令。一旦某步失败应先排查，避免对旧产物进行比对。

```powershell
$env:PYTHONUTF8 = '1'
& $python tools\test_match_report.py
if ($LASTEXITCODE -ne 0) { throw '比对器测试失败' }
& $python tools\build_configtool.py
if ($LASTEXITCODE -ne 0) { throw '原生构建失败' }
& $python tools\match_report.py --check
if ($LASTEXITCODE -ne 0) { throw '存在退化或报告生成失败' }
& $python tools\match_report.py --diff OnTimer
```

## 判定标准

- `config/configtool_symbols.csv` 中 `track` 行记录原版地址、长度、显示名和重建 MAP 修饰名。函数的当前匹配状态由报告动态计算。查找匿名命名空间时忽略路径哈希，实际文件比较保留该差异。
- `EXACT!` 要求函数长度、掩码位置、所有未掩码字节和已识别的引用一致。按指令解码，仅掩盖 HIGHLOW 地址和跨函数 E8/E9 的 rel32 字段。函数内部跳转偏移保留。已知引用包括被跟踪的直接调用和跳转目标、回调地址及导入槽。对于使用 x86 `jmp [index*4 + 表地址]` 且表紧跟函数体、按 4 字节对齐的情形，按 HIGHLOW 重定位读取表项，比较各分支相对函数起点的偏移和顺序。未知目标、其他间接调用及其他形式的跳转表仍需另行核对。
- `RAW` 表示取出的函数体原始字节相同。重建端取下一 MAP 符号之前的内容，剥离末尾 CC 填充和识别出的跳转表。函数边界仍需人工复核。
- `--check` 逐名检查 `config/configtool_baseline.txt`，新增匹配不能抵消已经验收的函数退化。CSV 的 data 行记录已知全局对象范围，bytes 行额外核对表内容，format 行解析 32 位 DirectInput 描述符、对象和 GUID。数据项单独检查，不计入函数总数。只在完整验证后更新该清单。
- 构建脚本成功代表原生编译、链接和资源嵌入成功。单独运行 `tools/compare_exe.py orig/gs_1.1/ConfigTool.exe build/ConfigTool.exe` 时，返回 0 才代表全文件一致。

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
