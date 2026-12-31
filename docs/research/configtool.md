# ConfigTool 研究记录

## 本机复现

下列命令在仓库根目录执行。脚本使用 Python 3.14、项目配置中的 MSVC 2010、两套 SDK 及已编译的 Boost 1.47.0 beta 1。原版文件校验值见 `orig/checksums.sha256`。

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
- `EXACT!` 要求函数长度、掩码位置、所有未掩码字节和已识别的引用一致。按指令解码，仅掩盖 HIGHLOW 地址和跨函数 E8/E9 的 rel32 字段。函数内部跳转偏移保留。已知引用包括被跟踪的直接调用和跳转目标、回调地址及导入槽。未知目标、间接调用和跳转表内容仍需另行核对。
- `RAW` 表示取出的函数体原始字节相同。重建端取下一 MAP 符号之前的内容，剥离末尾 CC 填充和识别出的跳转表。函数边界仍需人工复核。
- `--check` 逐名检查 `config/configtool_baseline.txt`，新增匹配不能抵消已经验收的函数退化。只在完整验证后更新该清单。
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

| 样本 | 交接源码 f9a2c56 | 当前源码 a36bb50 |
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

### 下一组验证

- CInputDialog 析构和两处删除析构的差异有关联。原版从栈上获取 this，当前构建从 ecx 读取，在两个调用点分别少 1 B 和 2 B。优先核查析构的引用以及编译器如何选择调用约定。
- CInputDialog::OnInitDialog 的差异集中在 map 插入调用的参数传递。沿链接后的模板实例及其全部调用点验证。
- 继续核对 DirectInput 初始化与枚举、原始库对象的引入和顺序，以及常量与可写数据的存放位置。任何新的源码假设均须通过现有 50 项回归检查。
