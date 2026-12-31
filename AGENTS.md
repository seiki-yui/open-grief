# OpenGrief 项目知识总纲与跨 Agent 交接手册（AGENTS.md）

> 本文档汇总了本项目截至 `2026-12-31` 的全部一手二进制体检数据、已验证本机工具链路径、关键避坑经验、工程铁律、目录与 Git 规范以及下一步 Milestone 1 行动清单。任何新接入的 AI Agent 或人类开发者阅读本文件后，即可零失真接管全部工作。

---

## 一、项目定位与核心目标

1. **一期（当前唯一焦点）**：
   - 将《Grief Syndrome》（黄昏小圆）原版 **1.1** 的 **`griefsyndrome.exe`**（同时兼容 1.0）以及配套 **`ConfigTool.exe`** 进行完整的、**逐字节对齐（Byte Matching）**的人类可读 C++ 反编译。
   - **首个突破口（Milestone 1）**：先拿下 `ConfigTool.exe` 的 100% 逐字节一致，以此用最小代价打穿 MSVC 10.0 RTM + `/MT` + `/O2 /GL /LTCG` + Boost.Filesystem v3 + 自动化字节比对流水线。
2. **二期（远期目标，当前暂不实施）**：
   - 将还原后的 C++ 源码移植到 Web 平台（WebAssembly / WebGL 2 / WebAudio / Gamepad API / 触屏 / WebRTC 2～3 人联机 / 本地 `.dat` MOD 挂载）。
   - 待一期完工并打上匹配标签后，再决定是在 `open-grief` 内新增 `ports/web/`（真 Monorepo，通过宏隔离）还是基于匹配标签独立派生 `web-grief` 仓库。

---

## 二、不可违背的工程铁律与环境红线

1. **逐字节还原原则（详见 [docs/逐字节一致计划.md](docs/逐字节一致计划.md)）**：
   - 必须通过自然、可读、符合原作者年代（2010–2011）习惯的 C++ 源码，使用与原版相符的原生工具链进行**原生编译、原生链接**，生成与原版逐字节一致的 EXE。
   - 尊重原版中可能存在的冗余代码、不合理实现或缺陷，不以现代编程习惯擅自重构。
   - **严禁**：自定义链接器、自行重定位、预设目标地址、强制控制函数/数据排列、修改/挂钩编译器或链接器、修改目标文件、回填机器码、手写汇编替代 C++、逐指令转写、寄存器模拟、嵌入原版机器码、以及通过虚假变量/无意义计算/人为填充/强行内联凑字节。
   - 仅允许对构建时间戳、PDB 标识等非确定性构建元数据在原生构建产物的副本上做必要后处理（以及复用原版资源段等）。
2. **版权与洁净室红线**：
   - 严禁将 `orig/` 中的原版 `.exe`、`.dat`、`downloads/` 安装包、`reference/` 外部参考仓库提交进 Git。
   - 严禁照搬 `phys-winner/pc_decomp_gs` 的静态重编译 C 代码（它本质是 x86 机器码转译为 C，不符合逐字节匹配与自然源码要求）；它仅可用于语义交叉印证及未来二期非 Windows 后端抽象参考。
3. **本机环境与交互规范**：
   - **`D:\Programs\` 一级目录红线**：严格保持原有的 5 个文件夹（`Chinese`、`Default`、`Environment`、`Games`、`Green`）及原有的 `EA Games.lnk`、`Steam Games.lnk`。所有新开发/逆向工具必须放在 `D:\Programs\Environment\` 下。
   - **语言规范**：思考、回复、文档与代码注释均使用简体中文；保留官方品牌名、编程语言保留字与标准技术缩写。
   - **Shell 注意事项**：本机默认终端为 **Windows PowerShell 5.1**，禁止使用 `&&` 或 `||` 连接命令（改用 `;` 并检查 `$LASTEXITCODE`），不要假定 `grep`/`head`/`tail`/`rm -rf` 等 POSIX 命令可用。

---

## 三、工作区目录结构、Git 规范与外部资产

### 3.1 远端仓库与网络
- GitHub 仓库：`https://github.com/seiki-yui/open-grief.git`
- 本机 Git 全局代理：`http.https://github.com.proxy = http://127.0.0.1:7897`（Clash 端口 `7897`）
- 下载经验：GitHub 走 `http://127.0.0.1:7897`；**微软 CDN（`download.microsoft.com`）直连 `--noproxy "*"` 远快于走代理**。
- 本机 Git 用户：`seiki-yui <2630557998@qq.com>`

### 3.2 多分支工作流
- **单仓策略**：一期只维护 `seiki-yui/open-grief` 一个仓库，不提前拆仓或引入高摩擦 Git Submodule。
- **主干**：`master`（稳定主线，对齐 `origin/master`，要求随时可构建且已匹配字节不倒退）。
- **短生命周期特性分支**（完成校验后合入 `master` 并清理）：
  - `infra/setup`：目录结构、工具链配置、`.gitignore`、交接文档（**当前所在分支**）
  - `m1/configtool`：Milestone 1 — `ConfigTool.exe` 100% 逐字节一致
  - `m2/third-party`：精确对齐 `libpng 1.5.2`、`zlib 1.2.5`、`Squirrel 2.2.2`、`Sqrat`、`Bullet`、`Boost`、`Ogg/Vorbis`
  - `m3/engine-*`、`m4/game-*`：按引擎与游戏模块分批还原合并

### 3.3 目录结构与 `.gitignore` 隔离边界
```text
d:\Administrator\Desktop\26-12-28 OpenGrief\
├── AGENTS.md              # [入库] 本文档：项目知识总纲与跨 Agent 交接手册
├── README.md              # [入库] 仓库说明与路线图
├── LICENSE                # [入库] GPL-3.0
├── .gitignore             # [入库] 隔离 orig/*（除 checksums）、downloads、build、reference 及二进制产物
├── docs/
│   └── 逐字节一致计划.md   # [入库] 工程最高准则
├── config/
│   └── project.toml       # [入库] 已验证工具链路径与双目标参数配置
├── orig/
│   ├── checksums.sha256   # [入库] gs_1.0 与 gs_1.1 共 11 个核心文件 SHA256
│   ├── gs_1.0/            # [已忽略] 原版游戏 1.0（含 griefsyndrome.exe、ConfigTool.exe、gs00~01.dat 等）
│   └── gs_1.1/            # [已忽略] 原版游戏 1.1（新增 gs02.dat）
├── src/
│   ├── common/            # [入库] 主程序与 ConfigTool 共用的底层代码
│   ├── config_tool/       # [入库] ConfigTool.exe 源码（Milestone 1）
│   ├── engine/            # [入库] 黄昏自研引擎层
│   ├── game/              # [入库] 游戏逻辑与 Sqrat 脚本绑定层
│   └── hook_dll/          # [入库] 增量实机验证 Hook DLL
├── third_party/           # [入库] 精确版本第三方开源库源码
├── tools/                 # [入库] Windows 原生构建、比对与 Ghidra 自动化脚本
├── reference/
│   └── th06/              # [已忽略] cirno-labs/th06 完整克隆（含 tools/ 子模块 decomp-tools）
├── build/                 # [已忽略] 构建输出、Ghidra 工程与临时比对产物
└── downloads/             # [已忽略] 离线安装包缓存（见 4.2 节，可随时按需清理）
```

### 3.4 外部可用参考与测试资产
- **`reference/th06/`**：`cirno-labs/th06` 完整参考仓库（含 `docs/exe-parity.md`、`project.toml`、`tools/` 下 `build.py` / `compare.py` / `compare_exe.py` / `peinfo.py` / `order.py` / `reorder.py` / `rsrc.py` / `render_progress.py` / `ghidra/*.java` 等）。
- **`D:\Programs\Games\Madoka\Grief Syndrome`**：真实游玩目录，含大量 mod、`replay/`、`gso.dll` 联机配置等，可自由用于实机测试与未来的自动化回放一致性回归测试（Replay Parity）。
- **`E:\Works\Code\23-07-06 SeikiGSTool.aardio`**：用户此前制作的 GS 启动器半成品。其中 **`lib\seiki\mgsc.aardio`** 已明确记录：
  - `config.dat`：第 5 字节（1-indexed）为音量，第 29 字节为全屏标志（`0x01`/`0x00`）；
  - `keyconfig.dat`（228 字节）：P1–P3 各 9 键（UP, DOWN, LEFT, RIGHT, OK, CANCEL, JUMP, MAGIC, PAUSE），每键 4 字节小端 DIK 键码（无效为 `0xFFFFFFFF`）。可直接加速 `ConfigTool.exe` 语义还原。

---

## 四、已验证的本机原生工具链与避坑指南

所有工具均采用**免安装/零污染方式**部署于 `D:\Programs\Environment\`，未运行微软老版安装器、未修改系统注册表或现有 VC++ 2010 Redist。完整路径记录在 [config/project.toml](config/project.toml)。

### 4.1 精确路径与环境变量组装
| 组件 | 路径 | 精确版本 / 关键说明 |
| --- | --- | --- |
| MSVC 10.0 RTM | `D:\Programs\Environment\MSVC10\Program Files\Microsoft Visual Studio 10.0\VC` | `cl.exe 16.00.30319.01`、`link.exe 10.00.30319.01`（由 `GRMSDKX_EN_DVD.iso` 内 4 个 MSI 通过 `msiexec /a` 解包：`vc_stdx86`、`WinSDKBuild_amd64`、`WinSDKWin32Tools_amd64`、`WinSDKTools_amd64`） |
| MSVC IDE DLL | `D:\Programs\Environment\MSVC10\Program Files\Microsoft Visual Studio 10.0\Common7\IDE` | 运行 `cl.exe`/`link.exe` 时需加入 `PATH` |
| Windows SDK 7.1 | `D:\Programs\Environment\MSVC10\Program Files\Microsoft SDKs\Windows\v7.1` | 含 `Bin\rc.exe`、`Include\Windows.h`、`Lib\{kernel32,user32,gdi32,ole32,imm32,winmm,uuid}.lib` |
| DirectX SDK (June 2010) | `D:\Programs\Environment\DXSDK_Jun10` | `tar.exe` 免安装提取 `Include`、`Lib\x86`、`Utilities\bin\x86`；含 `d3d9.h`/`d3dx9.h`/`dinput.h`/`dsound.h` 及对应 `.lib` |
| Boost 1.47.0 beta 1 | `D:\Programs\Environment\boost_1_47_0_beta1` | **已双证锁定**（发布于 `2011-06-21`）：① `exception_ptr.hpp` 行号 `123` 与 `class boost::exception_ptr` 签名精确匹配（1.47.0 正式版为行号 `124`，1.44–1.46.1 为 `typedef shared_ptr`）；② `dot_path(L".")` 走模板构造并拉入 `windows_file_codecvt` 与 46 个 `std::locale` facet（1.47.0 正式版新增 `path(const value_type* s)` 重载绕过 `codecvt()`）。静态库位于 `stage\lib\` |
| Ghidra 12.2 | `D:\Programs\Environment\Ghidra\ghidra_12.2_PUBLIC` | 已在 `support\launch.properties` 设置 `JAVA_HOME_OVERRIDE=D:\Programs\Environment\Java\openjdk-26.0.1` |
| OpenJDK 26.0.1 | `D:\Programs\Environment\Java\openjdk-26.0.1` | 供 Ghidra 12.2 使用（本机另装有 JDK 17、JDK 21） |
| Python | `D:\Programs\Environment\Python\3.14.6\python.exe` | 自动化分析、比对、构建脚本 |
| 7-Zip | `D:\Programs\Chinese\iFlytek\iFlyIME\3.0.1750\7z.exe` | 本机无全局 `7z`，需使用此路径提取 ISO 等镜像 |

构建脚本激活原生编译环境的标准环境变量：
```powershell
$msvc   = "D:\Programs\Environment\MSVC10\Program Files\Microsoft Visual Studio 10.0\VC"
$sdk    = "D:\Programs\Environment\MSVC10\Program Files\Microsoft SDKs\Windows\v7.1"
$common = "D:\Programs\Environment\MSVC10\Program Files\Microsoft Visual Studio 10.0\Common7\IDE"
$dx     = "D:\Programs\Environment\DXSDK_Jun10"
$env:PATH    = "$msvc\bin;$common;$sdk\Bin;$env:PATH"
$env:INCLUDE = "$dx\Include;$msvc\include;$sdk\Include"
$env:LIB     = "$dx\Lib\x86;$msvc\lib;$sdk\Lib"
```

### 4.2 离线安装包留档（`downloads/`，已忽略，约 1.7 GB）
| 文件 | 字节大小 | SHA256 |
| --- | --- | --- |
| `GRMSDKX_EN_DVD.iso` | `598,589,440` | `9f495e52f33d68125277cbca3565ce57904af7d506758a14691fa6e2479ad65c` |
| `DXSDK_Jun10.exe` | `599,455,936` | `705271dc83bfee54d9b94e028426e288d5f070784b7446d164f48ecfbb2a02cb` |
| `ghidra_12.2_PUBLIC_20261016.zip` | `569,712,708` | `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` |

（注：`D:\Administrator\Downloads\GRMSDKX_EN_DVD.iso` 重复副本已清理；工作区 `downloads/` 保留。）

### 4.3 已踩过并解决的关键坑
1. **Ghidra 12.2 需要 JDK 25+**：本机默认 `JAVA_HOME`/PATH 指向 Termurin JDK 21.0.11，直接运行会弹出交互提示要求手动选 JDK 25+；已在 `launch.properties` 锁定 `openjdk-26.0.1` 彻底解决。
2. **`analyzeHeadless.bat` 末尾含交互 `pause`**：命令行/脚本调用时若不传入 `stdin=subprocess.DEVNULL`，可能在出错或退出时挂起。
3. **PowerShell `Move-Item` / `os.rename` 对带隐藏 `.git` 子模块目录报 `WinError 5`**：移动类似 `reference/th06` 的仓库时可用 `robocopy /E /COPYALL` 后再清理原目录。
4. **Windows 老版安装器兼容性**：不要直接运行 `GRMSDKX_EN_DVD.iso` 的 `setup.exe` 或 `DXSDK_Jun10.exe`（易触发 `.NET 4` 检查报错或 `Error S1023`）。
5. **端到端烟雾测试关键破案**：用上述提取工具链以 `/MT /O2 /GL /GR /EHsc` + `/LTCG` 编译链接含 `d3d9.h`/`d3dx9.h` 的最小 `smoke.exe` 一次通过，其 Rich Header 同时出现了：
   - `ProdID=175 Build=30319`（`Utc1600_LTCG_CPP`）
   - `ProdID=157 Build=30319`（`Linker1000`）
   - **`ProdID=147 Build=30729`（Count=2）与 `ProdID=123 Build=50727`（Count=3）**
   → 直接证实原版 Rich Header 中的旧 Build 对象由 **Windows SDK / DirectX SDK 自带默认静态库**带入，并非神秘闭源第三方库！

---

## 五、目标程序一手逆向体检档案

### 5.1 核心原版文件校验和（见 [orig/checksums.sha256](orig/checksums.sha256)）
- `gs_1.0/griefsyndrome.exe`：`ef087f503cf9483bc4757b68724007a657992dd7c8a0a416d8c84c1960133124`
- `gs_1.1/griefsyndrome.exe`：`726e4bae33c7cf2fed0700ac24c23d87158ab36c23a193116bfdde04293c2893`
- `gs_1.0/ConfigTool.exe` & `gs_1.1/ConfigTool.exe`（完全相同）：`7d4a6d012e4112ebb072ce9ae6cbe1021c553fd692cd7c6bbc0fbbe30b0c91d6`
- `gs00.dat`：`60feca01c0466b6e3f65a6d100cd8b0911e72621738d33658a005187d6d63f65`
- `gs01.dat`：`3f84e6a3d9728f4085cb651efaaf6381f44052923e586dec423f0c113d4aab8b`
- `gs02.dat`（仅 1.1）：`fae3b559676a2959fad9531937819b1de689da33bb138282a601f4ebcc35d7a3`
- `keyconfig.dat`：`4caeed6be107be62824fafd736f79dbc4731e227791735c79af9bcb922e31851`

### 5.2 Target 1：`ConfigTool.exe`（Milestone 1 试金石）
- **基本参数**：`471,040` B，32 位 PE，Linker `10.0`，编译时间 `2011-08-09 02:14:41 UTC`（`0x4e409811`），ImageBase `0x00400000`，EntryPoint `0x0040E6B7`（RVA `0xe6b7`），Subsystem `2`（GUI），DllCharacteristics `0x8140`（ASLR + DEP）。
- **PDB 路径**：`C:\home\Sunfish\tf026-madoka\ConfigTool.pdb`（开发者 `Sunfish`）。
- **节区**：`.text`（VA `0x1000`, VSz `0x36a6a`）、`.rdata`（VA `0x38000`, VSz `0x9c18`）、`.data`（VA `0x42000`, VSz `0x90c0`, Raw `0x5800`）、`.rsrc`（VA `0x4c000`, VSz `0x27aac`）、`.reloc`（VA `0x74000`, VSz `0x4d18`）。
- **Data Directories**：含 `Import`、`Resource`、`BaseReloc`、`Debug`、`LoadConfig`（RVA `0x3c740`）、`IAT`。
- **Rich Header（XOR key `0x56ff0f1e`）**：
  | ProdID | Build | Count | 含义推测 |
  | --- | --- | --- | --- |
  | `158 (0x9e)` | `30319` | `23` | `Masm1000`（CRT 汇编） |
  | `131 (0x83)` | `30729` | `3` | VS2008 SP1 MASM |
  | `171 (0xab)` | `30319` | `66` | `Utc1600_CPP`（Boost/STL/库 C++） |
  | `170 (0xaa)` | `30319` | `154` | `Utc1600_C`（静态 CRT `/MT`） |
  | `147 (0x93)` | `30729` | `15` | WinSDK/导入相关 VS2008 SP1 对象 |
  | `1 (0x01)` | `0` | `157` | 导入表/符号对象 |
  | **`175 (0xaf)`** | **`30319`** | **`5`** | **`Utc1600_LTCG_CPP`（仅 5 个自研 `.obj`！）** |
  | `154 (0x9a)` | `30319` | `1` | `Cvtres1000`（资源编译） |
  | `157 (0x9d)` | `30319` | `1` | `Linker1000` |
- **导入表**（纯 Win32 Dialog API，无 MFC/ATL）：`KERNEL32.dll` (86)、`USER32.dll` (33)、`GDI32.dll` (5)、`ole32.dll` (2)、`IMM32.dll` (1)。
- **RTTI（共 92 个，极度清爽）**：
  - **自研核心类仅 7 个**：`CConfigDialog`、`CFileReader`、`CFileWriter`、`CInputDialog`、`CInputEdit`、`CNativeDialog`、`CNativeWindow`。
  - 其余为 `Boost.Filesystem v3`（含 `windows_file_codecvt`、`generic_error_category`、`system_error_category`）、`Boost.Exception`、`std::tr1::bind`/`function`（用于将对话框消息绑定到成员函数）与标准 STL locale facet。

### 5.3 Target 2：`griefsyndrome.exe`（1.1 主目标，兼顾 1.0）
- **1.0 vs 1.1 重大发现**：两版文件大小完全一致（`2,924,032` B），PE 编译时间完全一致（`2011-08-08 22:11:28 UTC`，`0x4e405f10`），**全文件仅偏移 `0x25966a` 处相差 1 字节**（`グリーフシンドローム ver1.00` → `ver1.10`）。1.1 玩法更新全部位于 `gs02.dat`。
- **基本参数**：32 位 PE，未加壳（`.text` 熵 `6.66`），Linker `10.0`，ImageBase `0x00400000`，EntryPoint `0x005AB4A3`（RVA `0x1ab4a3`），Subsystem `2`（GUI），DllCharacteristics `0x8140`（ASLR + DEP，带 `.reloc`）。
- **PDB 路径**：`C:\Users\nonotaro\Works\TF026_madoka\package\griefsyndrome.pdb`（开发者 `nonotaro`，项目代号 `TF026_madoka`）。
- **节区**：`.text`（VA `0x1000`, VSz `0x20cb33` 约 2.15 MB）、`.rdata`（VA `0x20e000`, VSz `0x7807b`）、`.data`（VA `0x287000`, VSz `0x27070`, Raw `0x1f200`）、`.rsrc`（VA `0x2af000`, VSz `0xb00`）、`.reloc`（VA `0x2b0000`, VSz `0x24d5a`）。
- **Rich Header（XOR key `0x815cdbf0`）**：
  | ProdID | Build | Count | 含义推测 |
  | --- | --- | --- | --- |
  | `158 (0x9e)` | `30319` | `64` | `Masm1000` |
  | `123 (0x7b)` | `50727` | `2` | VS2005 对象（SDK 默认静态库） |
  | `156 (0x9c)` | `21202` | `2` | 旧工具链对象 |
  | `10 (0x0a)` | `8168` | `22` | VC6 对象 |
  | `131 (0x83)` | `30729` | `3` | VS2008 SP1 MASM |
  | `171 (0xab)` | `30319` | `182` | `Utc1600_CPP` |
  | `170 (0xaa)` | `30319` | `208` | `Utc1600_C`（CRT + libpng/zlib/Ogg 等） |
  | `147 (0x93)` | `30729` | `17` | VS2008 SP1 / SDK 对象 |
  | `1 (0x01)` | `0` | `253` | 导入/符号对象 |
  | **`175 (0xaf)`** | **`30319`** | **`156`** | **`Utc1600_LTCG_CPP`（开启 `/GL /LTCG`！）** |
  | `155 (0x9b)` | `30319` | `1` | `Utc1600_LTCG_C`（可能含 1 个 LTCG C 文件） |
  | `154 (0x9a)` | `30319` | `1` | `Cvtres1000` |
  | `157 (0x9d)` | `30319` | `1` | `Linker1000` |
- **导出表**：共 180 个导出函数，全部为 **`png_*`**（`0x00518630`–`0x00526a40`），系静态链接 `libpng 1.5.2` 时编译宏触发 `__declspec(dllexport)` 所致（极佳的编译参数指纹线索！）。
- **导入表**（`/MT` 静态 CRT，未导入 `MSVCR100.dll`）：`KERNEL32.dll` (112)、`USER32.dll` (39)、`GDI32.dll` (15)、`ADVAPI32.dll` (1)、`ole32.dll` (3，COM 创建 DirectInput/DirectSound)、`WINMM.dll` (2)、`IMM32.dll` (5)、`d3dx9_43.dll` (38)、`d3d9.dll` (1)。
- **代码段 `.text` 精确疆域划分**（约一半为已知开源库，经 RTTI 虚表与字符串引用测绘）：
  | 地址区间 | 约大小 | 内容归属 |
  | --- | --- | --- |
  | `0x00401000` – `0x00518000` | ~1.14 MB | 游戏逻辑 + 黄昏自研引擎 + `Boost` / `Sqrat` / STL 模板实例化（主攻区） |
  | `0x00518000` – `0x0052b000` | ~76 KB | `libpng 1.5.2` + `zlib 1.2.5` |
  | `0x0052b000` – `0x00550000` | ~148 KB | `Squirrel 2.2.2 stable` 脚本虚拟机 |
  | `0x00550000` – `0x005aa000` | ~360 KB | `Bullet Physics` 碰撞检测引擎 |
  | `0x005aa000` – `0x0060db33` | ~400 KB | MSVC 10.0 静态 CRT/STL（EP `0x5ab4a3`）+ `Ogg/Vorbis` 等 |
- **优化特征**：16 字节对齐的 8,253 个候选函数起点中，仅 **4,548 个（55.1%）**以标准 `push ebp; mov ebp, esp`（`55 8b ec`）开头，证明开启了 Release 优化（`/O2` 级）与 `/GL /LTCG`。
- **729 个完整 RTTI 分类**：`Game/Engine` 313（剔除属性/Binder/TUserData 模板后 213 个核心类）、`std` 141、`Bullet` 137、`boost` 63、`Sqrat` 57、`Squirrel` 18。
  - 已暴露的局部回调成员签名示例：`Actor2D::ContactTestActor`、`Actor2D::SweepTestCollision`、`Actor2D::SweepTestCollisionOnGround`、`AttackObject::ContactTestAttack`、`Character::UpdateCollisionState`。
  - 源码指纹：`C:\Users\nonotaro\Works\boost\boost/exception/detail/exception_ptr.hpp`；脚本入口 `data/script/boot.nut`、`gs00.dat`～`gs03.dat`、`config.dat`。

---

## 六、方法论借鉴（`th06`）与针对 `/LTCG` 的改造

1. **直接吸收 `reference/th06/` 的成熟机制**：
   - 基于 Rich Header 锁定精准工具链与 `.obj` 划分边界；
   - `symbols.csv` 驱动全局地址、函数符号与外部引用；
   - 工具链脚本思路：`peinfo.py`、`compare_exe.py`、`order.py`、`reorder.py`、`rsrc.py`、`render_progress.py`、Ghidra 无头导出（`ExportFunctions.java` / `Decompile.java`）；
   - 双轨验证：**Hook DLL** 注入原版做增量实机验证 + **独立原生 EXE** 全量链接校验；
   - 重视 `.bss` 符号哈希排序以及未调用死代码对 `/OPT:REF`、`/OPT:ICF` 与导入表顺序的连锁影响。
2. **必须针对 OpenGrief 升级的差异**：
   - `th06` 是 Linux/Wine + MSVC 7.0 + **`/Od`**（无优化，可孤立单 `.obj` 比对函数字节）；
   - 本项目是 **Windows 原生 + MSVC 10.0 + `/O2 /GL /LTCG` + 大量第三方静态库**：LTCG 会产生跨 `.cpp` 内联、非导出函数自定义寄存器传参及激进 `/OPT:ICF` 折叠。因此必须：
     - 用 Python 直接驱动本机原生 `cl.exe` / `link.exe`；
     - 比对器支持 **LTCG 链接后**的函数级/节级/重定位掩码精确 diff，而不仅限于单 `.obj` 比对。

---

## 七、主要技术风险与应对策略

1. **`/GL` + `/LTCG` 范围界定与跨 TU 内联**：先在仅有 5 个 LTCG `.obj` 的 `ConfigTool.exe` 上彻底摸清 MSVC 10.0 RTM 的 `/LTCG` 代码生成、`/OPT:REF`、`/OPT:ICF` 与 `.data`/`.rdata` 合并规律。
2. **第三方开源库精确小版本与宏锁定**：`Boost`（含 Filesystem v3，推测 1.44–1.47）、`Bullet`、`Sqrat`、`Ogg/Vorbis` 对小版本号与宏极其敏感；优先在 Milestone 1 借助 `ConfigTool.exe` 精准锁定 `Boost` 版本。
3. **`libpng 1.5.2` 意外导出 180 个符号**：说明作者编译 libpng 时启用了导出宏（如 `PNG_IMPEXP` / `PNG_BUILD_DLL` 等），Milestone 2 时须还原该编译方式以同时匹配代码与导出表。
4. **旧 Build 对象与时间戳**：`Build=30729` / `Build=50727` 等已在烟雾测试中证实源自 SDK 默认静态库；PE 时间戳与 PDB GUID/RSDS 仅允许在最终副本上做确定性元数据对齐。

---

## 八、当前进度与 Milestone 1 起步清单

- **当前 Git 状态**：`master` 对齐 `origin/master`（`f14e9d1`）；当前位于 `infra/setup` 分支（已完成目录整理、`orig/checksums.sha256`、`config/project.toml`、`.gitignore`、`README.md` 与本 `AGENTS.md`，待审阅后合并至 `master` 并推送远端）。
- **Milestone 1（`m1/configtool`）起步步骤**：
  1. 将 `infra/setup` 合并回 `master` 并推送 GitHub，随后从 `master` 切出 `m1/configtool` 分支。
  2. 参照 `reference/th06/tools/ghidra/` 编写适配 Windows + Ghidra 12.2 的无头分析脚本，将 `orig/gs_1.1/ConfigTool.exe` 导入 `build/ghidra/` 完成全量分析，导出函数列表与伪代码至 `build/`，并生成初始 `config/configtool_symbols.csv`。
  3. 从 `ConfigTool.exe` 的字符串与异常/Filesystem v3 特征中精确锁定作者使用的 **Boost 小版本**（1.44 / 1.45 / 1.46 / 1.46.1 / 1.47）。
  4. 借助 `reference/th06/tools/rsrc.py` 与 `peinfo.py` 思路编写 `tools/` 下的原生构建与全量 EXE 对比脚本（支持 `ConfigTool.exe` 节表、Rich Header、导入表、符号与字节 diff）。
  5. 结合 `E:\Works\Code\23-07-06 SeikiGSTool.aardio\lib\seiki\mgsc.aardio` 的 `config.dat`/`keyconfig.dat` 结构线索，逐一还原 7 个自研类（`CNativeWindow`、`CNativeDialog`、`CFileReader`、`CFileWriter`、`CInputEdit`、`CInputDialog`、`CConfigDialog`）与 5 个 LTCG `.cpp` 单元，迭代直至原生编译链接出的 `build/ConfigTool.exe` 与 `orig/gs_1.1/ConfigTool.exe` **逐字节完全一致**，合入 `master` 并打标签 `v0.1-configtool`。
