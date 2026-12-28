# OpenGrief
将《Grief Syndrome》黄昏小圆字节对齐级反编译并移植到Web平台，并且支持MOD加载、多人联机等功能

目前仅是立项阶段，已经新建文件夹哩……

## 参考
- [Ritosa2333/eagler-touhou/ 东方 Online 计划](https://github.com/Ritosa2333/eagler-touhou/)
- [phys-winner/pc_decomp_gs/ 黄昏小圆安卓移植](https://github.com/phys-winner/pc_decomp_gs/)
- [Homukyo Studio](https://github.com/GriefSyndromeModderTools)

## 碎碎念
做一个这样的项目是我的梦想啊~

AI太强了……以前就在幻想把黄昏小圆反编译了，可惜没能力。  
现在是学习了一点点AI能力，希望在未来有空可以开始做这个项目吧……

话说刚立项发现github上面已经有俄罗斯大佬移植到安卓上了，超厉害的有木有…

## 画大饼

AI给的路线图…

### Phase 0：调研与基座搭建（当前）
- [x] 建立仓库与项目规划
- [ ] 梳理 `.dat` 资源包结构、Squirrel 脚本机制与游戏底层依赖
- [ ] 研究并参考 [`phys-winner/pc_decomp_gs`](https://github.com/phys-winner/pc_decomp_gs) 等已有项目的重编译与平台适配思路
- [ ] 敲定底层技术路线（源码级还原 / 静态重编译 / 运行时桥接）、构建工具链与目录规范

### Phase 1：Web 端原型与单机跑通
- [ ] 搭建面向 WebAssembly 的核心运行时与平台抽象层（渲染 / 音频 / 输入）
- [ ] 支持浏览器本地导入原版游戏文件，并通过 SHA-256 校验输入完整性
- [ ] 跑通浏览器端单机游玩（WebGL 2 / WebAudio）

### Phase 2：交互体验与确定性 Replay
- [ ] 统一适配键盘、鼠标、手柄（Gamepad API）与移动端触屏操控
- [ ] 锁定固定逻辑帧率与确定性随机数，保障跨环境行为一致
- [ ] 实现轻量化、便于分享的 Replay 录制与回放

### Phase 3：在线联机与本地 MOD 支持
- [ ] 基于 WebRTC DataChannel 实现 2～3 人在线合作（优先跑通零服务器手动信令，后续视需求补充联机大厅与 TURN 中转）
- [ ] 联机建房前自动比对玩家资源与 MOD 哈希，提示版本差异
- [ ] 借助浏览器本地存储（IndexedDB / OPFS）支持玩家自行挂载 `.dat` MOD 包，并探索可扩展的 Mod 加载机制

### Phase 4：全平台原生发行
- [ ] 桌面端：Windows / Linux / macOS / Chromebook
- [ ] 移动端：Android / iOS / HarmonyOS
- [ ] 持续完善多分辨率适配、语言本地化与性能兼容性
