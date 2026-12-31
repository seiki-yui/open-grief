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
- `EXACT!` 要求函数长度、掩码位置、所有未掩码字节和已识别的引用一致。按指令解码，仅掩盖 HIGHLOW 地址和跨函数 E8/E9 的 rel32 字段。函数内部跳转偏移保留。已知引用包括被跟踪的直接调用和跳转目标，以及导入槽。未知目标、间接调用和跳转表内容仍需另行核对。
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
