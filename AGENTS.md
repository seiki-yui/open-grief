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
  - `infra/setup`：目录结构、工具链配置、`.gitignore`、交接文档（**已合入 master 并清理**）
  - `m1/configtool`：Milestone 1 — `ConfigTool.exe` 100% 逐字节一致（**当前所在分支，进行中，尚未推送远端**）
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
- **RTTI（早期统计 92 个；用「去重 mangled 名正则」口径统计为 84 个，当前重建已 84/84 对齐，见第八章）**：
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
2. **第三方开源库精确小版本与宏锁定**：`Boost`（含 Filesystem v3，已锁定 1.47.0 beta 1）、`Bullet`、`Sqrat`、`Ogg/Vorbis` 对小版本号与宏极其敏感；Boost 已在 Milestone 1 中锁定为 **1.47.0 beta 1**（见 8.3）；其余库待 Milestone 2。
3. **`libpng 1.5.2` 意外导出 180 个符号**：说明作者编译 libpng 时启用了导出宏（如 `PNG_IMPEXP` / `PNG_BUILD_DLL` 等），Milestone 2 时须还原该编译方式以同时匹配代码与导出表。
4. **旧 Build 对象与时间戳**：`Build=30729` / `Build=50727` 等已在烟雾测试中证实源自 SDK 默认静态库；PE 时间戳与 PDB GUID/RSDS 仅允许在最终副本上做确定性元数据对齐。

---

## 八、当前进度总览（截至 `2026-12-31 13:45`，Milestone 1 进行中）

> **接手第一步**：`git checkout m1/configtool`（当前分支，HEAD=`73e8c7f`，工作区干净）→ 依次运行 `tools/build_configtool.py` 与 `tools/match_report.py`，应得到 **`51/52` 已定位、`34/52` `EXACT!`**、零警告零错误；若数字不符说明工作区被改动，请先 `git status` / `git diff` 排查。

### 8.1 Git 与远端状态
- 本地分支：`master`（`bedc89c`，即「补充跨Agent项目知识总纲与交接文档」，与 `origin/master` 一致）、`m1/configtool`（**当前所在，领先 master 约 17 个提交，尚未推送到 GitHub**）。`infra/setup` 已合入 master 并清理。
- 如需备份：`git push -u origin m1/configtool`（已配置 Clash 代理 `http://127.0.0.1:7897`；是否推送由用户决定）。
- `m1/configtool` 最近提交（由新到旧）：
  | 提交 | 摘要 |
  | --- | --- |
  | `73e8c7f` | 修正 `m_idToEdit` 键类型为 `int`、重排 TU2、`InitDirectInput` 改 `__stdcall` + `CDirectInputCleanup`，`CInputDialog::OnInitDialog` 对齐度 65.53%→88.85% |
  | `2552842` | **锁定 Boost 1.47.0 beta 1**，补齐 5-TU（新增 `FilePath.cpp/.h`、TU1 全局 `std::string`）；`34/52 EXACT`，RTTI `84/84`，导入表 `127/127` |
  | `79f96aa` | 合并 TU2（删除 `InputEdit.cpp`，并入 `ConfigDialog.cpp`），`FocusNextEdit` EXACT，31/52 |
  | `a1701a5` 及更早 | 逐步确定编译参数（`/EHsc`、`/arch:SSE2`、`/fp:fast`、`/Oy-` 等）、函数级比对工具与大批函数 EXACT |
- 提交规范：中文 commit message；提交前必须确认 `git status` 不含 `orig/`、`build/`、`downloads/`、`reference/`。

### 8.2 工具链脚本（`tools/`，均用 `D:\Programs\Environment\Python\3.14.6\python.exe` 运行）
| 脚本 | 作用 |
| --- | --- |
| `build_boost.py` | 以 `/MT /O2 /EHs /GR /GS` 原生编译 Boost（system + filesystem v3）为 `libboost_*-vc100-mt-s-1_47.lib`，输出到 `boost_1_47_0_beta1\stage\lib`，中间 `.obj` 在 `build/boost_1_47_0_beta1/` |
| `build_configtool.py` | 提取 `.res`/`.manifest`（`rsrc.py`）→ 编译 5 个 `.cpp`（`/MT /O2 /arch:SSE2 /fp:fast /Oi /Oy- /GL /Gy /GR /EHsc /GS /W3`）→ `link /LTCG /MANIFEST:NO /SUBSYSTEM:WINDOWS /OPT:REF /OPT:ICF /DYNAMICBASE /NXCOMPAT /TSAWARE /MAP` → `mt.exe` 嵌入清单 → 自动调用 `compare_exe.py`。输出 `build/ConfigTool.exe` 与 `build/ConfigTool.map` |
| `match_report.py` | **核心体检工具**：基于 `.map` + `.reloc` 的函数级掩码比对（52 个目标函数），输出「同位率 / difflib 对齐率 / EXACT!」；`--diff <关键字>` 打印首个差异偏移及前后字节流。已修复 `0f 8x e8/e9` 长条件跳转被误判为 call 的掩码 bug，并自动剥离函数尾部 switch 跳转表 |
| `compare_exe.py` / `peinfo.py` / `rsrc.py` | 整 EXE 对比（PE 头/Rich Header/节区/导入表）、PE 解析、资源抽取 |
| `analyze_ghidra.py` + `tools/ghidra/` | Ghidra 无头反编译；`build/decomp/config_tool/<8位小写地址>.c` 已含 `ConfigTool.exe` 全部 399 个函数（`build/` 被忽略，丢失可重跑） |

### 8.3 已实证锁定的编译配置（不要再怀疑，已用大量 A/B 实验验证）
- **ConfigTool 工程**：见上表 `build_configtool.py` 参数。`/EHsc`（工程）与 `/EHs`（Boost 官方 bjam 默认）是**双轨**；`/arch:SSE2 /fp:fast` 才能生成原版的 `movd/cvtdq2ps/comiss`；`/Oy-` 保留 `ebp` 帧；去掉 `/Oi`、`/Gy`、`/Zi` 对结果无影响，`/Ob1`、`/Ox`、去 `/Oy-` 均变差。
- **Boost 精确版本 = `1.47.0 beta 1`（2011-06-21，`D:\Programs\Environment\boost_1_47_0_beta1`）**：双证 ①`exception_ptr.hpp` 的 `throw_line(__LINE__)` 恰为第 123 行（正式版 124 行）；②`path.hpp` 无 `path(const value_type*)` 重载，`dot_path(L".")` 走模板构造 → `wchar_t_codecvt_facet()` → `windows_file_codecvt` + 46 个 `std::locale` facet。旧目录 `boost_1_47_0`（正式版）已弃用，`config/project.toml` 已指向 beta1。
- 原版源码路径指纹：`C:\home\lib\boost\...`（Boost 位于作者 `Sunfish` 机器）。匿名命名空间哈希 `?A0x51480d9e`（原版）与我们的 `?A0x01aeca34` 不同，仅因 `error_code.cpp` 编译路径不同，**无法也无需对齐**（属于最终元数据级差异，见 8.7）。

### 8.4 原版 ConfigTool 的真实 5 个 LTCG 编译单元（已还原）
| TU | 源文件（本仓库） | 原版地址范围 / 特征 |
| --- | --- | --- |
| 1 | `FileIO.cpp/.h`（`CFileReader`、`CFileWriter`、`g_Config`、`ResetConfigDefaults`、`LoadConfigFile`、`SaveConfigFile`、全局 `std::string g_baseDirectory("")`） | `0x00401770–0x00401b80`；XCU `0x00437340..0x00437370`（3 个 boost::system 初始化 + 空串） |
| 2 | `ConfigDialog.cpp/.h`、`InputDialog.h`、`InputEdit.h`、`CInputEdit`、`CInputDialog`、`CConfigDialog`、`WinMain` | `0x00401b80–0x00403800+`，**原版把 InputEdit/InputDialog/ConfigDialog/WinMain 编在同一个 `.cpp`**，函数顺序：`CInputEdit` → `CInputDialog` → `CConfigDialog::CConfigDialog` → `OnInitDialog` → `ResetKeyDefaults` → `OnTabChange` → `FocusNextEdit` → `OnTimer` → `OnHScroll` → `OnDefault` → `OnOK` → `OnCancel` → `OnClose` → `OnDestroy` → `WinMain` |
| 3 | `DirectInput.cpp/.h` | `0x00408390–0x004096xx`。注意：原版 `GetPressedPadInput` 位于 `0x00401bc0`（紧邻 TU2 开头），但我们把它放在 `DirectInput.cpp` 才不会被内联进 `OnTimer`（移入 `ConfigDialog.cpp` 会使 `OnTimer` 变为 904B，见 8.6）；这是当前最优折中而非最终真相 |
| 4 | `NativeWindow.cpp/.h`（`CNativeWindow`、`CNativeDialog`） | `0x004099a0–0x0040a5xx` |
| 5 | `FilePath.cpp/.h`（`CModulePath` 全局 `char[260]` + `InitModulePath()`；`griefsyndrome.exe` 内同构对象位于 `0x006ab5a8`） | 在 ConfigTool 中无存活函数，仅其 `<boost/filesystem.hpp>` 引用的 `path.obj` 被 `link` 自然解入，XCU `0x00437400..0x00437430` |

### 8.5 当前量化成绩（`build/ConfigTool.exe` vs 原版）
- **整体**：`468,992 B`（原 `471,040 B`，差 `2,048 B`）；`.text` RawSz **`0x36c00` 完全相等**，VSz `0x36b2a`（原 `0x36a6a`，多 192 B）；`entry_rva` `0xe6a7`（原 `0xe6b7`，差 16 B）；`.rdata` VSz `0x99d8`（原 `0x9c18`）；`.data` VSz `0x8e60`（原 `0x90c0`）；`.rsrc` 内容匹配 99.98%（首差异 `+0x451`，待节区尺寸收敛后复测）；
- **导入表 127/127 完全一致**（KERNEL32 86、USER32 33、GDI32 5、ole32 2、IMM32 1，函数名逐一相同）；**RTTI 84/84**（去重口径，仅 2 个 boost 匿名命名空间哈希名不同）；
- **Rich Header**：`(158,30319,23)`、`(175,30319,5)`、`(154,30319,1)`、`(157,30319,1)` 已精确；仍差 `(131,30729,3)` 我们 2、`(170,30319,154)` 我们 142、`(171,30319,66)` 我们 64、`(147,30729,15)` 我们 11、`(1,0,157)` 我们 132；
- **函数级（`match_report.py`，52 项）**：已定位 51，**`EXACT!` 34 项**：
  - `FileIO` 12/12：`CFileReader::Open/Read/GetReadBytes/GetFileSize`、`CFileWriter::Open/Write`、`Open(string)`、`Close`、`Seek`、`ResetConfigDefaults`、`LoadConfigFile`、`SaveConfigFile`
  - `CInputEdit::CInputEdit`、`~CInputEdit`、`CInputDialog::CInputDialog`
  - `CConfigDialog::CConfigDialog`、`ResetKeyDefaults`、`FocusNextEdit`、`OnDefault`、`OnCancel`、`OnDestroy`、`WinMain`
  - `InitKeyboard`、`UpdateGamepads`、`GetGamepadName`、`EnumAxesCallback`
  - `CNativeDialog::DialogProc`、`CNativeWindow::CNativeWindow`、`~CNativeWindow`、`Unsubclass`
  - Boost：`windows_file_codecvt::do_in`/`do_out`、`generic_error_category::message`、`system_error_category::message`
- **其余 18 项（原版长度 / 当前长度 / 同位率 / 对齐率）**：
  | 函数 | 长度 | 同位率 | 对齐率 | 备注 |
  | --- | --- | --- | --- | --- |
  | `CConfigDialog::OnOK` | 512/512 | 99.02% | 94.53% | 仅 1 处寄存器分配（`eax` vs `edx`） |
  | `CConfigDialog::OnClose` | 51/51 | 96.08% | 94.12% | 同类寄存器分配差异（`[esi+4]` 载入寄存器） |
  | `CConfigDialog::OnHScroll` | 170/170 | 95.88% | 96.47% | 同类 |
  | `CInputEdit::OnPaint` | 369/369 | 90.24% | 89.70% | 同类 |
  | `CConfigDialog::OnTabChange` | 156/156 | 88.46% | 88.46% | `ebx/edi` 函数指针寄存器互换 |
  | `CInputDialog::~CInputDialog` | 228/228 | 47.81% | 91.23% | 栈帧 `sub esp,8` vs `0xc` |
  | `CInputDialog::OnMessage` | 133/133 | 75.19% | 84.96% | 寄存器分配 |
  | `CInputDialog::OnInitDialog` | 624/623 | 63.30% | 88.85% | 差 1 字节，差异集中在内联 `Subclass` 与 `map::operator[]` 的 `insert` 调用 |
  | `CConfigDialog::`scalar dtor'`` | 126/128 | 63.28% | 98.43% | 少 2 字节（原版 `lea eax,[esi+0xa70]; push eax` 栈传参，我们用 `lea ecx` 寄存器传参） |
  | `IsPadInputPressed`（`CheckPadInput`） | 361/361 | 83.38% | 91.69% | 前 `0x11c` 字节一致，仅 `case 0x20D..0x20F` 的 `xor al,al; ret` 摆放不同 |
  | `GetPressedPadInput` | 110/106 | 87.27% | 93.52% | 原版函数开头 `push edi` 先于边界检查 |
  | `CNativeWindow::OnMessage` | 222/224 | 28.12% | 56.50% | `bool handled` 初始化 `c6 45 ff 00`（栈）vs 寄存器 |
  | `CNativeWindow::WindowProc` | 363/372 | 27.15% | 91.16% | 后 230+ 字节一致；开头 `msg` 比较顺序不同 |
  | `ReleaseDirectInput` | 320/331 | 46.53% | 58.06% | 原版常量 0 用 `edi` 复用，`g_padStates.clear()` 为 `rep movsd` 元素搬移，我们走 `memmove` |
  | `EnumJoyCallback` | 395/515 | 43.88% | 60.88% | 原版比我们多 120 B（缺失的应是内联展开的 `vector::push_back`/`std::string` 构造等），局部栈帧 `0x294` |
  | `CConfigDialog::OnInitDialog` | 1690/1586 | 47.57% | 66.54% | 原版**未**内联 `InitDirectInput`（独立调用 `0x408390`），我们内联了；`EnumGamepads` 原版内联 |
  | `CConfigDialog::OnTimer` | 748/624 | 43.58% | 64.29% | 原版 `GetPressedPadInput` 两处都**不内联**（调用 `0x401bc0` ×2）、`FocusNextEdit` 仅 1 处调用（尾合并） |
  | `InitDirectInput` | —/142 | — | — | 在我们的构建里被内联，未独立存在 |

### 8.6 已验证无效或有害的尝试（请勿重复）
1. `FileIO.cpp` 中调用 `boost::filesystem::exists` 等：误拉 `operations.obj`（含 `CreateHardLinkW`）；`LoadConfigFile` 里放 `static ... = path::codecvt()` 会污染 70B。**TU5 的 `InitModulePath()` 才是正确且自然的方式。**
2. `CheckPadInput` 的 `case 0x20C..0x20F` 改成共用尾 `return 0;` 或用「`!= 0xFFFF && ...`」复合条件：对齐率变差（`83.38%` 反而降到 `82.27%`），当前版本为最优。
3. `GetPressedPadInput` 改为正向 `if (padIndex>=0 && ...)` 单出口，或搬到 `ConfigDialog.cpp`：被内联进 `OnTimer` 并使其 `.text` 增大，已回退。
4. `CNativeWindow::WindowProc` 开头 `&&` 链、`switch`、嵌套 `if` 三种写法均为 363 B（原版 372 B），尚无解。
5. `ReleaseDirectInput` 把 `g_padStates` 元素包成带析构 / 带 `operator=` 的 `JoyStateWrapper`：均未产生原版 `rep movsd`，已回退。
6. `EnumJoyCallback` 中 `DWORD numButtons = caps.dwButtons;` 局部变量：变差。
7. `match_report.py` 前期的 `0f 8x e8` 误掩码已修复；`InitDirectInput` 的符号正则已兼容 `__stdcall` 修饰名。
8. 编译参数 A/B（`/Ob1`、`/Ox`、去 `/Oy-`）无益；不要再改。

### 8.7 距离 100% 逐字节一致还差什么（后续路线图）
**A. 函数体级（优先，预期高回报）**
1. `CConfigDialog::OnTimer`（−124 B）与 `OnInitDialog`（+104 B）：这两个函数互相关联——让 `InitDirectInput` **不被内联**（原版是独立函数，`ret 8`，被 `OnInitDialog` 在 `+0x3e2` 调用），同时 `GetPressedPadInput` 在 `OnTimer` 内两处均保持调用。思路：研究原版 `InitDirectInput`/`GetPressedPadInput` 阻止内联的自然原因（例如被其它 TU 也调用、含 EH、较大、或定义位置/调用次数），而不是用 `noinline`（**铁律禁止**）。
2. 寄存器分配类差异（`OnOK/OnClose/OnHScroll/OnPaint/OnTabChange/OnMessage/~CInputDialog`）：共同点是原版先把 `[this+4]`（`m_hWnd`）装入 `eax` 参与 `push`，我们则落在 `ecx/edx`。假设：原版通过 `GetHandle()` 之类的小访问器、或表达式求值顺序不同（例如先取 `m_hWnd` 再计算其它参数）；逐函数实验。
3. `ReleaseDirectInput`/`EnumJoyCallback`：还原 `vector<DIJOYSTATE>` 的真实元素类型（原版 `clear()` 展开为元素逐个拷贝的 `rep movsd` 循环，说明元素类型不可 `memmove`），以及 `g_padDevices.push_back` 的内联形态。
4. `CNativeWindow::WindowProc`/`OnMessage`、`scalar dtor` 的 2 字节差异。
**B. 全局布局级**
5. `.text` 多 192 B、`.rdata` 少 `0x240`、`.data` 少 `0x260`：待函数体收敛后再看；可能与 `g_KeyNameTable`/`g_PadNameTable` 的 `const` 与否、字符串池顺序、`g_baseDirectory`/XCU 数量有关。
6. Rich Header 计数（`170/171/147/1/131`）差额：对应库对象数量，需随上面两项收敛后复测。
**C. 最后一步（允许的元数据后处理）**
7. PE 时间戳 `0x4e409811`、PDB 路径 `C:\home\Sunfish\tf026-madoka\ConfigTool.pdb` 与 RSDS GUID：仅在构建产物**副本**上对齐；`.rsrc` 首差异 `+0x451` 需再查。
8. 达成 `ConfigTool.exe` 100% 逐字节一致后：合入 `master` → 打标签 `v0.1-configtool` → 启动 Milestone 2（`griefsyndrome.exe` 第三方库精确对齐：`libpng 1.5.2`、`zlib 1.2.5`、`Squirrel 2.2.2`、`Sqrat`、`Bullet`、`Ogg/Vorbis`，并复用 8.3 的 Boost beta1 与编译参数经验）。

### 8.8 工作约定与本机坑（新增）
- **UTF-8 BOM 会被意外剥掉**：`src/config_tool/*.{h,cpp}` 必须是 **UTF-8 BOM + 单 CRLF**，否则 MSVC（CP936）报 `C4819` 甚至吞代码。`edit_file`/部分编辑器会丢 BOM（本轮提交后发现工作区 BOM 被剥，已恢复）。**每次编辑后、编译前**运行：
  ```powershell
  @'
  import glob, os
  for p in sorted(glob.glob(r"src/config_tool/*")):
      if os.path.splitext(p)[1].lower() in (".h", ".cpp"):
          raw = open(p, "rb").read()
          if raw.startswith(b"\xef\xbb\xbf"): raw = raw[3:]
          text = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n").replace(b"\n", b"\r\n")
          open(p, "wb").write(b"\xef\xbb\xbf" + text)
  '@ | D:\Programs\Environment\Python\3.14.6\python.exe -
  ```
- PowerShell 5.1：禁用 `&&`/`||`；多行 Python 用上面的 `@' ... '@ | python -` 形式，避免引号转义问题；`dumpbin /disasm` 不可用（缺 `msdis170.dll`），用 `.map` + `.reloc` + Python 读 PE。
- 迭代循环：改源码 → 补 BOM/CRLF → `build_configtool.py` → `match_report.py`（看 EXACT 数与长度）→ `match_report.py --diff <函数名>`（看首个差异）→ 与 `build/decomp/config_tool/<地址>.c` 的 Ghidra 伪代码对照 → 只保留正向改动，退化立即回退。
- 铁律提醒：不得使用 `noinline`/`#pragma optimize`/汇编/虚假变量凑字节；尊重原版缺陷（`"Delele"`、`Unsubclass` 漏写 `&` 拷贝 map、`OnMouseClick` 用 `GetDlgItem`、`LOWORD(wParam)` 等）。
- 沟通偏好：全程简体中文；用户喜欢「一轮内多做些工作」并在结束时给出成绩单表格与下一步；用户已明确批准的流程是「单仓 + 按里程碑短生命周期分支」。
- 对话历史不在仓库内：**本文件即完整交接依据**。如需更多细节可看 `docs/逐字节一致计划.md`、`config/project.toml` 与 `git log`。
