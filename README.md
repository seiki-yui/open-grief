# OpenGrief

将《Grief Syndrome》（黄昏小圆）1.1 原版程序及配套 `ConfigTool.exe` 进行**原生编译、原生链接、逐字节对齐（Byte Matching）**的人类可读 C++ 反编译，并在一期完工后探索 Web 平台移植与联机/MOD 扩展。

> **本项目使用AI辅助开发。**

> **版权声明**：本仓库不包含任何原版游戏可执行文件、资源包（`.dat`）、音乐、美术素材或微软工具链安装包。使用本仓库构建与校验时，请自行准备正版游戏文件并放入 `orig/` 目录（可通过 [orig/checksums.sha256](orig/checksums.sha256) 核验完整性）。
>
> **接手开发**请先读 [2027-01-02 交接快照](GEMINI.md)，再看 [AGENTS.md](AGENTS.md) 和[逐字节一致计划](docs/逐字节一致计划.md)。使用 Gemini 时可直接复制[交接提示词](docs/Gemini交接提示词.txt)。

## 当前进展

Milestone 1 正在还原配置工具 `ConfigTool.exe`。**整份 EXE 尚未逐字节一致。** 2027-01-02 的原版头文件路径构建已通过以下检查。

- 跟踪的 78 个函数全部通过掩码及已知引用检查，其中 41 个函数体原始字节相同。
- 262 个 LTCG 代码块和其余 1,401 个 MAP 区间均可与原版逐一对应。检查允许地址、排列和块间对齐变化。其中 1,041 个区间的原始字节完全相同，可用 `--check-raw` 逐项复核。
- 实机对照默认覆盖 25 组情形，包括保存、取消、主音量和全屏的边界值、音量往返、切换输入页、恢复默认、部分设置、跨目录启动、文件占用及重试。加 `--single-instance` 可另测重复启动与退出后重开。
- 入口、Rich Header、127 个导入槽位和整个资源节相同。只读节中的指针、异常记录和 SafeSEH 入口已对照代码核验。全部 5,912 处基址重定位的字段位置和指针目标均能按所属区间对应。

当前开发分支为 `m1/configtool`。应用源码及原始匹配清单最近更新于 `69f0a02`。2027-01-02 的完整回归已通过 122 项单测、共享接口、两种路径构建、缓存复建和 26 组实机对照。

| 检查口径 | 原版 Boost 头文件路径 | 本机 Boost 头文件路径 |
| --- | ---: | ---: |
| 跟踪函数原始字节相同 | 41 / 78 | 31 / 78 |
| 原始字节相同的代码区间 | 1,041 / 1,663 | 872 / 1,663 |
| 同址的代码区间 | 1,149 / 1,663 | 1,149 / 1,663 |
| 对应区间内不同字节 | 4,008 / 220,178 | 4,391 / 220,178 |
| 代码节同位相同字节 | 143,269 / 224,256 | 143,032 / 224,256 |

正式原版路径重建文件为 470,528 B，原版为 471,040 B。同一次回归中，整份文件同位相同 380,360 B，计入长度差后仍差 90,680 B。构建元数据会让整文件计数略有波动。配对比较会跟随区间移动，整文件比较使用固定偏移。上述数字均不能换算成项目完成度。

剩余重点为同体函数折叠和异常记录顺序、补零区中 7 个引用目标的位移、两处 Boost 匿名类型编号，以及重定位节的 512 B 长度差。最近一轮研究未增加正式原始匹配。[三条研究线的已核实结果](docs/research/configtool.md#交接时复核的三条线索)已单独记录。

[构建与验证步骤](docs/research/configtool.md) 包含工具链、离线依赖、脱离原版的缓存构建、实机测试与实验记录。最终验收以完整 EXE 比较为准。

---

## 核心原则

严格遵循 [docs/逐字节一致计划.md](docs/逐字节一致计划.md)：
- 使用与原版相符的原生工具链（**MSVC 10.0 RTM `16.00.30319.01` / Linker `10.00.30319.01` + Windows SDK 7.1 + DirectX SDK June 2010**）。
- 通过自然、可读、符合原作者年代习惯的 C++ 源码原生编译与链接生成 EXE。
- 禁止自定义链接器、手写汇编替代 C++、机器码回填、虚假填充或修补产物主体字节等非原生手段。

---

## 目录结构

```text
OpenGrief/
├── docs/                  # 工程规范、逐字节一致计划与分析文档
├── orig/                  # [已忽略] 原版游戏文件；仅 checksums.sha256 入库
│   ├── gs_1.0/
│   ├── gs_1.1/
│   └── checksums.sha256
├── src/                   # 人类可读反编译 C++ 源码
│   ├── common/            # 主程序与 ConfigTool 共用的底层代码
│   ├── config_tool/       # ConfigTool.exe 源码（Milestone 1）
│   ├── engine/            # 黄昏自研引擎层
│   ├── game/              # 游戏逻辑与 Sqrat 脚本绑定层
│   └── hook_dll/          # 增量测试用 Hook DLL
├── third_party/           # 精确版本第三方开源库源码
├── config/                # project.toml 与符号表 CSV
├── tools/                 # 构建、逐字节比对与 Ghidra 自动化脚本
├── reference/             # [已忽略] 外部参考仓库（如 cirno-labs/th06）
├── archive/               # [已忽略] 本地长期交接档案
├── build/                 # [已忽略] 构建产物与 Ghidra 工程
└── downloads/             # [已忽略] 临时安装包缓存
```

---

## Git 多分支工作流

- `master`：稳定主线分支，要求随时可构建、已匹配目标不倒退。
- 按里程碑或模块开短生命周期特性分支，完成校验后合并回 `master` 并清理：
  - `infra/setup`：目录结构、工具链配置、`.gitignore` 与基础脚本
  - `m1/configtool`：Milestone 1 — `ConfigTool.exe` 100% 逐字节一致
  - `m2/third-party`：精确对齐 `libpng 1.5.2`、`zlib 1.2.5`、`Squirrel 2.2.2`、`Sqrat`、`Bullet`、`Boost`、`Ogg/Vorbis`
  - `m3/engine-*`、`m4/game-*`：按引擎与游戏模块分批还原合并

---

## 参考

- [cirno-labs/th06](https://github.com/cirno-labs/th06) — 东方红魔乡逐字节匹配反编译（工程工作流与验证思路参考）
- [Ritosa2333/eagler-touhou/ 东方 Online 计划](https://github.com/Ritosa2333/eagler-touhou/)
- [phys-winner/pc_decomp_gs/](https://github.com/phys-winner/pc_decomp_gs/) — 黄昏小圆安卓移植
- [Homukyo Studio](https://github.com/GriefSyndromeModderTools)

---

## 碎碎念

做一个这样的项目是我的梦想啊~

AI太强了……以前就在幻想把黄昏小圆反编译了，可惜没能力。  
现在是学习了一点点AI能力，希望在未来有空可以开始做这个项目吧……

话说刚立项发现github上面已经有俄罗斯大佬移植到安卓上了，超厉害的有木有…

---

## 路线图

### 一期：原生逐字节匹配反编译（当前）
- [x] 建立仓库、项目规范与 `orig/checksums.sha256` 校验基线
- [x] 部署纯净 MSVC 10.0 RTM (`16.00.30319.01`)、Win7 SDK、DirectX SDK June 2010 与 Ghidra 12.2
- [ ] **Milestone 1**：完成 `ConfigTool.exe` 100% 逐字节匹配（验证 `/MT /O2 /GL /LTCG`、Boost 与自动化比对闭环）
- [ ] **Milestone 2**：精准对齐 `griefsyndrome.exe` 的开源第三方静态库（`libpng 1.5.2`、`zlib 1.2.5`、`Squirrel 2.2.2`、`Sqrat`、`Bullet`、`Boost`、`Ogg/Vorbis`）
- [ ] **Milestone 3**：还原黄昏自研引擎层与资源/渲染/音频/物理封装
- [ ] **Milestone 4**：还原游戏主体与 Sqrat 脚本绑定层，实现 `griefsyndrome.exe` 1.1（及 1.0）100% 逐字节一致

### 二期：Web 平台移植与功能扩展（一期完成后启动）
- [ ] 搭建面向 WebAssembly 的核心运行时与平台抽象层（WebGL 2 / WebAudio / Gamepad API / 触屏）
- [ ] 支持浏览器本地导入原版游戏文件，并通过 SHA-256 校验输入完整性
- [ ] 确定性 Replay 录制回放、WebRTC 2～3 人在线合作与浏览器本地 `.dat` MOD 挂载
- [ ] 视需求推进全平台原生发行（桌面端 / 移动端）
