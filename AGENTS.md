# OpenGrief 项目知识总纲与跨 Agent 交接手册（AGENTS.md）

> 本文档汇总截至 `2027-01-02` 的二进制检查结果、本机工具链路径、工程约定、目录与 Git 规范以及 Milestone 1 后续工作。接手先读[交接快照与续做清单](GEMINI.md)，再核对本文第二、三、八章和[逐字节一致计划](docs/逐字节一致计划.md)。运行命令和历次证据见 [ConfigTool 研究记录](docs/research/configtool.md)。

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
  - `m1/configtool`：Milestone 1 — `ConfigTool.exe` 100% 逐字节一致（**进行中，已在 GitHub 建立同名跟踪分支**）
  - `m2/third-party`：精确对齐 `libpng 1.5.2`、`zlib 1.2.5`、`Squirrel 2.2.2`、`Sqrat`、`Bullet`、`Boost`、`Ogg/Vorbis`
  - `m3/engine-*`、`m4/game-*`：按引擎与游戏模块分批还原合并

### 3.3 目录结构与 `.gitignore` 隔离边界
```text
d:\Administrator\Desktop\26-12-28 OpenGrief\
├── AGENTS.md              # [入库] 工程规范、环境及当前基线
├── GEMINI.md              # [入库] 切换会话时的交接快照、未完成实验和验收清单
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
├── archive/               # [已忽略] 不可再生的本地交接档案，禁止随 build 清理
├── build/                 # [已忽略] 构建输出、Ghidra 工程与临时比对产物
└── downloads/             # [已忽略] 离线安装包缓存（见 4.2 节，可随时按需清理）
```

### 3.4 外部可用参考与测试资产
- **`reference/th06/`**：`cirno-labs/th06` 完整参考仓库（含 `docs/exe-parity.md`、`project.toml`、`tools/` 下 `build.py` / `compare.py` / `compare_exe.py` / `peinfo.py` / `order.py` / `reorder.py` / `rsrc.py` / `render_progress.py` / `ghidra/*.java` 等）。
- **`D:\Programs\Games\Madoka\Grief Syndrome`**：真实游玩目录，含大量 mod、`replay/`、`gso.dll` 联机配置等，可自由用于实机测试与未来的自动化回放一致性回归测试（Replay Parity）。
- **`E:\Works\Code\23-07-06 SeikiGSTool.aardio`**：用户此前制作的 GS 启动器半成品。其中 **`lib\seiki\mgsc.aardio`** 已明确记录：
  - `config.dat`：从第 5、29 字节开始分别存放主音量和全屏标志（从 1 计数）。实机已核对两者均为 4 字节小端整数。全屏读取时非零为真，写回 0 或 1；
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
| Boost 1.47.0 beta 1 | `D:\Programs\Environment\boost_1_47_0_beta1` | **已双证锁定**（发布于 `2011-06-21`）：① `exception_ptr.hpp` 行号 `123` 与 `class boost::exception_ptr` 签名精确匹配（1.47.0 正式版为行号 `124`，1.44–1.46.1 为 `typedef shared_ptr`）；② `dot_path(L".")` 走模板构造并拉入 `windows_file_codecvt` 与 46 个 `std::locale` facet（1.47.0 正式版新增 `path(const value_type* s)` 重载绕过 `codecvt()`）。项目静态库位于 `build/boost_1_47_0_beta1/lib/` |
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

### 4.2 离线安装包留档（`downloads/`，已忽略，约 2.18 GB）
| 文件 | 字节大小 | SHA256 |
| --- | --- | --- |
| `GRMSDKX_EN_DVD.iso` | `598,589,440` | `9f495e52f33d68125277cbca3565ce57904af7d506758a14691fa6e2479ad65c` |
| `DXSDK_Jun10.exe` | `599,455,936` | `705271dc83bfee54d9b94e028426e288d5f070784b7446d164f48ecfbb2a02cb` |
| `ghidra_12.2_PUBLIC_20261016.zip` | `569,712,708` | `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` |
| `VS10-KB2542054-x86.exe` | `277,212,136` | `8fdb2183bb7fe46959512b837e0ba9d40ee372b9e6bf281ed962d44a185502cd` |
| `boost_1_47_0_beta1.7z` | `42,479,968` | `87d5ef746b4dd92201bd9cae7b5f0aacb380b47ffe6ab6e1c2d4edf11ad130f0` |
| `boost_1_47_0.zip`（仅作对照） | `90,593,052` | `af0a51757bf15d019bb342f6ecd3969f9c9d652dc3fdf6d74af0acf8077b1ad0` |

（注：`D:\Administrator\Downloads\GRMSDKX_EN_DVD.iso` 重复副本已清理，工作区 `downloads/` 保留。）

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
- **RTTI（不限制长度时两边各 92 个类型名，90 个相同，2 个匿名命名空间不同）**：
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

## 八、Milestone 1 交接基线（2027-01-02）

**先读 [ConfigTool 研究记录](docs/research/configtool.md)**。其中列出离线依赖安装、验证命令、边界证据及近期实验。

### 8.1 接手与 Git

- 当前开发分支 `m1/configtool`。先运行 `git status --short --branch` 和 `git log -5 --oneline`，保留本地未提交修改。本次交接前已核实 GitHub 上的研究记录提交为 `7c79ce7`，应用源码和区间清单的最近变更为 `69f0a02`。后续进度以实际 Git 输出为准。旧对话中的 `af3f39b` 和 `e914938` 均为历史节点。不要检出旧版本来接手。
- 源码复核点为 `69f0a02`。主对话框只在 ConfigDialog.cpp 内使用，类和唯一静态实例在同一声明中定义。相比 `e914938`，构造与删除析构的七个异常处理区间全部同址，原版头文件路径新增七个原始匹配，本机路径新增五个，两边都没有退化。窗口登记实现在 NativeWindow.cpp，对话框按 WindowMap::value_type 插入。相比 `1242bb7` 新增九个原始内容相同的运行库区间。文件类的字符串 Open 与 Close 在各自类后定义，配置长度使用 DWORD，手柄按钮计数保存在 int 向量中。主对话框编译单元引入 Boost.Bind，依据是共享头文件静态对象间距和实际构建结果，成员回调仍采用 std::tr1::bind。相比 `7208fcb`，原路径新增六个原始函数体匹配，其中两个在本机路径下也匹配。`347a42a` 起按实际头文件路径逐名锁定原始函数体。按研究记录执行完整流程。跟踪函数 78/78，LTCG 区块 262/262，其余 MAP 区间 1,401/1,401。原始文件仍有差异。
- 只提交明确列出的工程文件，提交说明使用中文。不要提交本地归档、原版文件、构建产物、下载包或参考工程。用户已授权常规提交及推送到 `origin/m1/configtool`，核对目标、差异和远端提交后自行决定。禁止强推。本轮不合并 `master`，不打完成标签。
- 重要历史节点包括 `79f96aa` 的 TU2 合并、`2552842` 的 Boost beta 1 和五编译单元、`73e8c7f` 的有符号映射键、`70b57e4` 的指令级掩码、`e41e330` 的调试目录及 `44a5fc6` 的窗口和输入逻辑。

### 8.2 工具链脚本（`tools/`，均用 `D:\Programs\Environment\Python\3.14.6\python.exe` 运行）
| 脚本 | 作用 |
| --- | --- |
| `prepare_vc10_crt.py` | 离线核对 KB2542054 更新包，提取并逐项校验 x86 静态库和调试符号。构建时优先使用这组运行库，编译器与链接器沿用 RTM。 |
| `build_boost.py` | 以 `/MT /O2 /EHs /GR /GS /Z7` 原生编译 system 和 filesystem v3，归档至 `build/boost_1_47_0_beta1/lib/`。首次构建自动执行，单独运行会强制重编。 |
| `build_configtool.py` | 核验原件和资源，编译五个单元，原生归档、链接并用 mt.exe 嵌入清单。生成 `build/ConfigTool.exe`、MAP 和 PDB。支持 `--original-boost-path` 以及 `--cached-resources`。 |
| `check_ltcg.py` | 检查 262 个区块。`--full-text` 追加运行库区间，`--rdata` 包含前两项并核对整个只读节及全部重定位，后者要求复现原版头文件路径。用 `--check-raw` 逐项检查 `config/configtool_regions.csv`。本机路径锁定 872 段，原版路径锁定 1,041 段。 |
| `check_configtool_layout.py` | 用 `check_ltcg.py --layout` 在完整代码检查后按对应区间解释地址差异。默认汇总差异只涉及同一目标位移的前五组区间。加 `--detail` 列出全部组的来源地址和单字段差异。两种路径均可用。加 `--check-against DIR` 对照同一路径模式下保存的 EXE 与 MAP，任一原始匹配区间退化时返回 1。 |
| `check_configtool_icf.py` | 由 `check_ltcg.py --icf` 调用，先做全代码检查，再用相同对象临时链接，对照同体函数折叠位置。两种路径均可用，`--detail` 列出例外。 |
| `check_configtool_image.py` | 校验两版原件、PE 结构、Rich、导入槽、RTTI、资源、可写数据与重定位。与原路径构建配套时加 `--original-boost-path`。 |
| `check_configtool_shared.py`、`check_configtool_dialog.py` | 前者独立链接共享库并验证接口，后者在临时目录分别运行原版和重建版，比较 8 组常规操作、3 组音量和全屏边界值、1 组音量往返、2 组输入页切换、6 组部分设置载入、2 组跨目录启动和 3 组文件占用情形。加 `--single-instance` 另测重复启动、`/NoMutex` 和退出后重开，期间会短暂使用与游戏共用的互斥量。 |
| `match_report.py` | 从 `config/configtool_symbols.csv` 读取 track 行，使用 Capstone 5 解码并核对已知目标、全局对象成员偏移及紧邻函数的 x86 跳转表，另验控件 ID 和三组 DirectInput 格式表。`--diff 关键词` 定位差异，`--check` 按实际路径逐名检查掩码、引用和 RAW 基线。正式验收使用 `--check --original-boost-path`，防止误用本机路径构建。 |
| `compare_exe.py` / `peinfo.py` / `rsrc.py` | 整 EXE 对比（PE 头/Rich Header/节区/导入表）、PE 解析、资源抽取 |
| `analyze_ghidra.py` + `tools/ghidra/` | Ghidra 无头反编译；`build/decomp/config_tool/<8位小写地址>.c` 已含指定导出区间内 399 份伪代码（`build/` 被忽略，丢失可重跑） |

### 8.3 已做对照实验的编译配置
- **ConfigTool 工程**：编译采用 `/MT /O2 /arch:SSE2 /fp:fast /Oi /Oy- /GL /Zi /Gy /GR /EHsc /GS /W3`，链接采用 `/LTCG /DEBUG /INCREMENTAL:NO /OPT:REF /OPT:ICF /MANIFEST:NO /SUBSYSTEM:WINDOWS /DYNAMICBASE /NXCOMPAT /TSAWARE /MAP`。`/EHsc`（工程）与 `/EHs`（Boost 官方 bjam 默认）是**双轨**；`/arch:SSE2 /fp:fast` 才能生成原版的 `movd/cvtdq2ps/comiss`；`/Oy-` 保留 `ebp` 帧；早期单独移除 `/Oi`、`/Gy` 未见提升，现使用 `/Zi` 配合链接器生成调试目录，`/Ob1`、`/Ox`、去 `/Oy-` 均变差。
- **Boost 精确版本 = `1.47.0 beta 1`（2011-06-21，`D:\Programs\Environment\boost_1_47_0_beta1`）**：双证 ①`exception_ptr.hpp` 的 `throw_line(__LINE__)` 恰为第 123 行（正式版 124 行）；②`path.hpp` 无 `path(const value_type*)` 重载，`dot_path(L".")` 走模板构造 → `wchar_t_codecvt_facet()` → `windows_file_codecvt` + 46 个 `std::locale` facet。旧目录 `boost_1_47_0`（正式版）已弃用，`config/project.toml` 已指向 beta1。
- 原版源码路径指纹：`C:\home\lib\boost\...`（Boost 位于作者 `Sunfish` 机器）。匿名命名空间哈希 `?A0x51480d9e`（原版）与我们的 `?A0x01aeca34` 不同，已实测编号随静态库源码路径变化，头文件目录不足以确定原版静态库的编译目录。编号位于 .data，必须研究自然生成条件，禁止按元数据回填。

### 8.4 五个 LTCG 编译单元

| 当前源文件 | 链接方式 | 主要内容 |
| --- | --- | --- |
| `ConfigDialog.cpp` | 直接链接 | 包含 `ConfigData.h`、`FileIO.h`、主对话框、输入页和编辑控件。还包含键名和控件表、全局配置与 WinMain。 |
| `DirectInput.cpp` | `Common.lib` | 输入对象、键盘、手柄、鼠标和枚举回调。 |
| `FilePath.cpp` | `Common.lib` | 模块路径、文件辅助接口及 Boost.Filesystem 依赖。 |
| `NativeDialog.cpp` | `NativeUI.lib` | 对话框创建、初始化、消息转发及对话框过程。 |
| `NativeWindow.cpp` | `NativeUI.lib` | 窗口过程、消息分派、登记表、子类化及共享窗口操作。 |

五个 LTCG 对象有 Rich Header 证据。两组静态库的分法、原文件名以及未在配置工具内存活的方法均属于工程推断。归档使用 `lib.exe /LTCG`，由链接器按引用选择对象。

### 8.5 当前成绩

以下均为 `--original-boost-path` 模式的结果。默认路径使用更长的头文件名，不能将两套报告混用。

| 检查项 | 原版 | 重建 |
| --- | ---: | ---: |
| 文件长度 | 471,040 B | 470,528 B |
| 入口 RVA | 0xe6b7 | 0xe6b7 |
| .text / .rdata 虚拟大小 | 0x36a6a / 0x9c18 | 0x36a6a / 0x9c18 |
| .data / .rsrc 虚拟大小 | 0x90c0 / 0x27aac | 0x90c0 / 0x27aac |
| .reloc 虚拟大小 / 有效目录长度 | 0x4d18 / 0x30ac | 0x4b18 / 0x30a4 |
| HIGHLOW | 5,912 | 5,912 |

- 78 个跟踪函数中 41 个原始函数体相同。262 个 LTCG 区块中 104 个同址、101 个原始函数体相同。其余 1,401 个 MAP 区间中 1,045 个同址、940 个原始内容相同。三类数字有重叠，不能相加。
- 代码段同位相同 143,269 / 224,256 B。只读节同位相同 39,230 / 40,448 B，核对 2,117 个指针、140 个 SafeSEH 入口和 11,068 B 异常区。允许地址、记录排列及调试元数据变化的检查已通过。`d5dc657` 起，`--rdata` 另逐项核对 5,912 处 HIGHLOW 的位置与目标。1,156 处字段移动，576 处目标地址变化，两项可重叠。
- 两种路径均已核对可写节末尾补零区的 256 个引用目标。其中 63 个由 24 个对象解释，覆盖 7 个位移。其余 193 个目标要求同址。详见研究记录的补零区检查。
- Rich 九项、键值、127 项导入和实际槽位、31 项资源及整个资源节均一致。三组 DirectInput 格式表共 311 项。可写节仅两个匿名编号有差异，原样相同的 RTTI 名称为 90/92。
- 2027-01-02 的正式回归（本机编号 s290）中，原版头文件路径和缓存资源重建均为 380,360 / 471,040 B 同位相同，计入缺少的 512 B 后共差 90,680 B。两次构建互差 4 B 元数据。完整文件比较返回 1。当前不得标记 Milestone 1 完成。
- 1,663 个区间共 220,178 B。原版路径同址 1,149 个、RAW 1,041 个，配对后差 4,008 B，涉及 2,921 个地址字段。本机路径同址 1,149 个、RAW 872 个、跟踪 RAW 31 个，配对后差 4,391 B。同址、RAW、掩码与引用通过、整文件同位相同分别统计。
- 已通过 122 项单测、两种路径构建与检查、原版路径缓存资源复建、共享接口测试和 25 组默认实机加一组单实例对照。复核日志及命令见[交接快照](GEMINI.md)。临时路径可能仅有 1,040 或 871 个 RAW，不能降低仓库中的正式锁定值。

### 8.6 早期失败实验（只适用于当时的源码和参数组合）
1. `FileIO.cpp` 中调用 `boost::filesystem::exists` 等：误拉 `operations.obj`（含 `CreateHardLinkW`）；`LoadConfigFile` 里放 `static ... = path::codecvt()` 会污染 70B。当前由 `FilePath.cpp` 中的 `CModulePath::Initialize` 自然引入路径操作。
2. `CheckPadInput` 的 `case 0x20C..0x20F` 改成共用尾 `return 0;` 或用「`!= 0xFFFF && ...`」复合条件：对齐率变差（`83.38%` 反而降到 `82.27%`），旧实验数据仅供对照。现已通过各分支独立返回及分层判断 POV 方向解决。
3. `GetPressedPadInput` 改为正向 `if (padIndex>=0 && ...)` 单出口，或搬到 `ConfigDialog.cpp`：被内联进 `OnTimer` 并使其 `.text` 增大。第三轮改用统一输入对象后，移回 `ConfigDialog.cpp` 已保住 OnTimer 的两次调用。
4. `CNativeWindow::WindowProc` 开头 `&&` 链、`switch`、嵌套 `if` 三种写法均为 363 B（原版 372 B）。现已合并三种失焦条件及默认处理出口，372 B 通过检查。
5. `ReleaseDirectInput` 把 `g_padStates` 元素包成带析构 / 带 `operator=` 的 `JoyStateWrapper`：均未产生原版 `rep movsd`，已回退。第三轮将释放操作还原为统一输入对象的成员方法后已通过。
6. `EnumJoyCallback` 中 `DWORD numButtons = caps.dwButtons;` 局部变量使对齐率下降。第三轮修正枚举失败分支后已通过。
7. 旧版按字节扫描 E8/E9 会误掩码，已改用指令解码并增加回归测试。
8. 编译参数 A/B（`/Ob1`、`/Ox`、去 `/Oy-`）未见提升。

### 8.7 剩余工作

临时对照已由原生链接复现文件长度、五个节和全部数据目录，前 1,024 B 仅余时间戳与校验值差异。后续五份样本还通过全部代码、只读节和重定位的结构检查，但均丢失九个已验收原始函数体，仍以 8.5 节为准。详见[文件类定义位置与原版文件头](docs/research/configtool.md#文件类定义位置与原版文件头)。

1. 继续研究原生链接对同体函数的折叠选择，尤其是文件读写类、消息映射模板和 `0x0041d7ee–0x0042b2ef` 内的 locale 实例。区分同址、函数体一致与引用一致。用 `--rdata --check-raw` 和 PE 检查防止局部改进掩盖其他退化。
2. 查清窗口登记表初始化标志与 Boost 异常对象的位置、静态 Boost 库编译目录、重定位目录与节尾零值空间差异。保留原生构建产物。仅时间戳、PDB 标识等非确定性元数据及相关校验可在副本中处理，匿名编号和节大小不得修补。
3. 完成全文件逐字节验证后，再按项目工作流合入 master、打标签 `v0.1-configtool` 并进入 Milestone 2。

### 8.8 并行研究和交接

- 已结束的批次与尚未收尾的三条线分开记录在 [GEMINI.md](GEMINI.md)。优先看 [研究记录中的最新排除项](docs/research/configtool.md#交接时复核的三条线索)。历史搜索的范围是已存档样本，不能据此认定其他写法一定无解。
- 用户要求在环境支持时由主智能体明确分配 2～3 条独立研究线。依赖过强时降低并发。子线仅在各自独立目录内编译，隔离源码、对象、库、PDB、输出、临时文件与可写缓存。原版 Boost 路径联接由主智能体独占管理。主智能体独立复核、集成、回归、提交与推送。无并行能力时串行复用研究计划并说明实际执行方式。
- 每条线使用相同绝对目录、参数和依赖，按对照、候选、恢复对照重建。对照前后若不一致，先查路径和缓存。保存命令、源码差异、逐项得失、失败原因与复验入口。先查已有记录，优先解决共同根因。主输出 `build/ConfigTool.*` 每次构建会覆盖，注意分路径保留同一次的 EXE、MAP 和 PDB。
- 项目运行期间有实际进展时简报，每小时做一次综合汇报，列各方向实际收益、退化与下一步。暂停、断电或切换会话前，记录最后已验证的提交和未完成的实验。

### 8.9 工作约定与本机坑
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
- 迭代循环：改源码 → 补 BOM/CRLF → `build_configtool.py` → `match_report.py --check`（检查逐项退化及长度）→ `match_report.py --diff <函数名>`（看首个差异）→ 与 `build/decomp/config_tool/<地址>.c` 的 Ghidra 伪代码对照 → 只保留正向改动，退化立即回退。
- 铁律提醒：不得使用 `noinline`/`#pragma optimize`/汇编/虚假变量凑字节；尊重原版缺陷（`"Delele"`、`Unsubclass` 漏写 `&` 拷贝 map、`OnMouseClick` 用 `GetDlgItem`、`LOWORD(wParam)` 等）。
- 沟通偏好：全程简体中文；用户喜欢「一轮内多做些工作」并在结束时给出成绩单表格与下一步；用户已明确批准的流程是「单仓 + 按里程碑短生命周期分支」。
- 本地历史位于 `archive/conversations/`，不入库。优先阅读 dialogue.txt，详细记录仅查阅已提取的 TXT。不得直接读取 `transcript_full.jsonl`。现有 TXT 足以查阅历史。如需重新抽取，先转换成 TXT 后再阅读。公开的技术交接依据为本文件、交接快照、研究记录、配置和 Git 历史。
