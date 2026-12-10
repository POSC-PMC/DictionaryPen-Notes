# 构建、安装与运维：版本一致性比“命令返回 0”更重要

本章为 S/R。没有构建/签名/发布安装包，没有执行生产脚本或修改源项目；工具和发布规则属于来源快照，不是向任意设备下发命令的授权。

## 1. 固定编译链，不等于冻结一整套过时开发服务器

项目维护独立 Falcon 构建包：固定上游 archive，验证整体完整性，按白名单提取/逐项校验，再应用明确补丁；替换外层 Rollup/Terser/Less 等工具但保留固件专用编译器和格式。显式离线包校验失败时不偷偷联网回退。

**经验**：供应链校验、兼容性和依赖扫描各有范围。npm audit 为零不覆盖缓存中的厂商编译器、QuickJS 二进制或所有 native 依赖。工具版本和补丁输入不匹配就停止，不能靠 audit fix --force 绕过设备约束。

核对入口：`build-tools/falcon/prepare.cjs`、`source.json`、`src/`、README 与构建/预览测试。当前维护链声明 Node 18 兼容要求，不能机械沿用旧工程的 Node 16 或任意最新 Node 指南。

## 2. bundle 开关不是跨项目的永久禁令

主程序使用分包/懒加载，独立安装器使用另一套入口与单 bundle 配置；QuickJS 日期、BigNum 和 bytecode 配置也与目标匹配。

**经验**：看到旧案例“single bundle 黑屏”或“import 不可用”，不能直接禁止所有同名选项。核对实际编译器、输入配置和包闭包，再做同变量对照。桌面预览使用真实编译模板和 native mock，但不能证明原生模块加载、安装或物理渲染。

核对入口：主程序/安装器 `package.json`、`build-tools/falcon/src`、`scripts/keyboard-bundle-policy.cjs`、bundle/startup 测试。

## 3. 多 ABI 构建不共享“找得到就用”的 native 库

RK、CVI、RV1106 分目标 staging、输出和应用身份；检查 ELF machine、libc、所需 API 和嵌入运行时。嵌入 archive、生成头的缓存摘要和最终库内容必须一致。

**经验**：同名 `.so`、一次成功编译或新 blob 文件不证明最终包已更新。缺失新目标产物必须失败，不回退旧库；保留 sysroot/CRT/浮点 ABI/符号版本证据。构建临时目录、下载、缓存与产物只到 Git 忽略路径。

核对入口：`scripts/build-device-target.mjs`、`verify-native-target.mjs`、`verify-embedded-runtime.mjs`、`native/build*.sh`、`native/toolchain/` 与目标构建测试。

## 4. AMR 结构、清单、摘要、签名和安装结果分别验

项目的上传校验限制 ZIP 路径/类型/条数、必需入口、目标 AppID、版本和 manifest 形状；发布目标另有受信字段、规范序列化和 Ed25519 签名。客户端还校验下载大小/摘要及应用身份。

**经验**：manifest 有 MD5/size 字段，不等于上传解析器已经把每个 payload 都重新计算过；必须明确哪层做哪种校验。旧 MD5 证书用于格式/完整性，不等于发布方身份认证。整包签名也不自动提供单调版本防回滚：受控回退与候选被正式目标替换需单独设计。

核对入口：`server/src/update/amr-validator.js`、`release-manifest.js`、`release-service.js`、`native/src/AppUpdater/`、AMR/签名/目标测试。发布说明可编辑与二进制目标不可变也应分别处理。

## 5. 独立安装器复用信任核心，不复用整套大应用启动负担

安装器查询受信目标、验证目标、检查已安装状态，然后下载/安装/启动；controller 用 generation 和可释放等待处理取消、重试及销毁。安装器与应用各有独立身份和目标。

**经验**：版本相同可作为是否下载的策略条件，却不能宣称所有安装文件已逐项完整验证。旧轮询必须释放，不然新重试会被旧 running 卡住。TLS/证书资源、动态加载、子进程回收、CLI 输出/退出状态和页面启动都需要独立检查。

核对入口：`installer/src/services/installer-controller.js`、`installer-native/src/`、共享 AppUpdateCore/Trust、安装器目标/生命周期/native 测试。不得以 uninstall 作为普通更新默认步骤。

## 6. 发布范围从实际差异决定，不从版本号猜

来源工作流要求待发布改动进入干净、固定的本地主分支，构建/归档/激活都核对同一 SHA。设备-only 变化不必无条件部署服务器；协议或 native/runtime 联动变化则要比较所有消费者和兼容关系。

**经验**：文档、构建成功和历史授权不自动授权生产操作。先读取当前部署身份和真实差异，分开 app/server/both；联合发布先安排客户端兼容和回退，再按当次授权执行。记录实际包/原生库/工具链来源，不能用候选的测试哈希代替正式重建产物。

核对入口：`deploy/RELEASE_WORKFLOW.md`、`deploy/release/`、`scripts/release-amr.mjs`、`scripts/deploy-server.mjs`、发布工作流测试。

## 7. 不可变代码发布与持久状态升级分开回滚

项目用 Git 归档、逐文件校验、新 release 目录、原子切换、preflight/健康检查和回执；配置、凭据、数据库、资料与备份在代码发布目录之外。

**经验**：不要在线逐文件修补，也不要在多个 release 共享的依赖目录打补丁。代码目录可切回，不代表新 schema、未决退款/清理任务和节点持久日志能直接倒退。回滚需验证兼容性、停止相关写入并保留新业务行，不能简单覆盖旧数据库快照。

核对入口：发布 executor、`deploy/server-release/`、数据库迁移/事务、GPU/network activation helper 与失败恢复测试。

## 8. 主控健康不代表所有浏览节点一致

节点清单、GPU 型号/驱动、显示容量、runtime、网络例外、服务 UID 和活动会话随时间变化。systemd drop-in、EnvironmentFile、凭据传递、Nginx、共享 UDP 和容量 worker 均是运行状态的一部分。

**经验**：每次发布实时盘点全部注册节点，分别核对应用 SHA、native/runtime、配置、能力和真实健康；已是同一候选的节点不无故重启。配置任务先排空/锁定，持久配置与活动状态都验证，失败恢复旧配置。不要抄历史主机名列表当现状。

核对入口：`deploy/profiles/`、systemd/Nginx 模板、容量/服务资源/网络/GPU helpers、`server/scripts/preflight.js` 与配置事务测试。

## 9. 监控、自动维护和受控反馈不是“随便跑个 root 脚本”

项目有健康 watchdog、备份、主机监控、容量/资源 worker、存储报告和反馈 CLI。它们分别有身份、输入、锁、节流和副作用范围。

**经验**：自动修复也要避免重复并发、无界重启和误删；报告命令与执行命令明确分离。只读检查不应扩大秘密文件权限；高权限 wrapper 把凭据交给服务用户，不把密钥放命令行或输出。每次变更回读状态并保留恢复路径。

核对入口：`deploy/UNATTENDED.md`、`deploy/host-monitor/`、`unattended-maintenance.py`、容量/资源 worker、备份/反馈 wrapper 与相关测试。本章未执行这些脚本。
