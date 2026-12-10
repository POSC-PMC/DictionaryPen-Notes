# 架构、身份与会话：状态不是一句“已连接”

证据口径见 [索引](README.md)。本章为 S/R；旧事故的发生与修复效果若被提及，属于 H，不是本轮在线复测。

## 1. 入口能启动，不代表部署角色正确

项目区分控制节点、浏览器节点和旧式单机入口。控制面负责身份、业务状态、准入和协调；浏览节点持有浏览器、显示、媒体和资料。角色入口会核对配置，控制节点还检查不应残留的本地浏览器资料。

**经验**：先确定谁是状态权威、谁持有资料，再拆进程。仅更换监听端口不能把单机系统变成安全的集群。兼容入口也不是允许把互相矛盾的角色配置混在一起。

核对入口：`server/src/control/main.js`、`server/src/node/main.js`、`server/src/runtime/standalone.js`、`server/src/control/local-profile-check.js`、`server/src/control/services.js`。

## 2. 用户名、SKU、AppID、设备身份与令牌不可互换

用户名用于展示和重命名，SKU 是能力/型号线索，AppID 绑定安装/更新目标，设备 ID 关联资料和权益；普通浏览令牌与 bootstrap 令牌有不同作用范围。旧客户端缺少 SKU 时，不能抹掉已有观测。

**经验**：不能按用户名授予网络例外，不能用 SKU 代替 ABI 探测，也不能拿“能购买/查询售后”的身份直接播放媒体。序列号摘要保护存储隐私，不自动构成防克隆的硬件证明。认证路由还必须核对令牌用途、设备状态和阻断标记。

核对入口：`server/src/control/device-service.js`、`server/src/control/http-helpers.js`、`server/src/security/device-network-access.js`、`device/src/services/device-identity.js`、设备/令牌 HTTP 测试。

## 3. 客户端重复 acquire，不能重复创建浏览器

启动可能经历排队、分配显示、沙箱、浏览器辅助扩展、校准和首帧。请求超时后再次轮询，如果每次都新建，会放大负载并遗留进程。

项目按设备/会话保存进行中的启动 Promise、已准备但尚未交付的结果以及需要交付的失败。响应等待预算与启动任务寿命分离。

**经验**：轮询读取同一项被拥有的工作；短连接超时不是后台任务失败。失败结果也要交给后续轮询，不能静默启动另一份。对关闭/取消设置 fence，让迟到创建结果走回收而非重新准入。

核对入口：`SessionCoordinator.acquire/_waitForStart/_startRuntime`、`server/test/session-coordinator.test.js`、`device/src/services/home-session.js`、`home-session`/`startup-flow` 测试。

## 4. 排队公平性与资源准入要共享权威

设备许可、节点范围、并发槽位、可用内存/进程预算、资料迁移或回收状态共同决定能否开始。队列有租约和所属连接，不能无限保留离线资格。

**经验**：相同容量配置必须同时用于新会话、迁移预留和后台任务。UI 显示“无限”或配置为 0 的语义必须与资源保护区分；不限制业务并发，不代表取消内存、任务数或 GPU 显示上限。不能凭一台节点的历史并发样本承诺集群容量。

核对入口：`server/src/session-capacity.js`、`security/resource-policy.js`、`security/memory-budget.js`、`security/task-budget.js`、`cluster/capacity-control.js` 及对应测试。

## 5. disconnect、resume、finish 是互相影响的操作

断开保留会话、恢复同一浏览器、彻底结束会话不是同一个动作。项目为正在断开、恢复、结束的会话保存独立互斥状态；等待异步步骤之后重新核对所有权和当前 runtime。

**经验**：不要用“先查状态，再 await，再写旧状态”推进生命周期。旧 disconnect 不能把已经 ended 的行写回 reserved；恢复不能与旧流停止交错；退出只取消自身连接的排队租约，不能误取消另一个所有者。

核对入口：`SessionCoordinator.disconnect/_disconnectSession/_resumeRuntime/_finishSession`、会话并发/重连测试、`server/src/worker/worker-client.js`。

## 6. close 失败不能立刻归还容量

项目在 runtime 真正关闭前保留 admission 槽位、runtime 引用和清理状态；失败保留状态并按时间节流重试，旧票据先撤销，清理完成后才标记 ended。这里不代表实现规定了固定的最大重试次数。

**经验**：把数据库行标成结束不等于回收成功。过早释放会让新实例与旧进程争抢资料、显示和媒体端口；仅删除内存 Map 还会失去继续清理的身份。失败应保留可恢复状态并报告，而不是吞掉异常后宣称成功。

核对入口：`SessionCoordinator._doFinishSession`、`server/src/runtime/main.js`、`server/src/worker/browser-worker.js`、Worker 关闭/退出测试。

## 7. 后台音频是有租约的资源状态，不是 UI 开关

后台播放、视频暂停、返回宽限、播放上限和网络恢复各有期限。项目将后台音频租约与会话绑定，恢复前等待视频暂停/停止任务完成；全标签关闭与故障恢复走不同路径。

**经验**：隐藏页面不应随意结束正在允许的后台音频，退出应用也不能只关画面而留下服务端浏览器。心跳或旧回调不能无限延长返回期限。谁创建租约，谁负责撤销和停止资源。

核对入口：`server/src/control/background-audio-leases.js`、`SessionCoordinator` 的后台方法、`device/src/services/background-audio.js`、`device/src/services/app-lifecycle.js`。音频路由见 [媒体章](media-and-native.md)。

## 8. 观测要覆盖“已收到请求”之后的阶段

控制面 HTTP 成功、节点 RPC 接受、浏览器创建、媒体接收器启动、首帧可见和输入准备是不同事实。阶段耗时需要同一时钟或明确的校准方法，不能相加不同样本的中位数。

**验收建议**：对断线、迟到成功、重复请求、关闭失败和服务重启分别注入故障；检查业务状态、真实进程/资源归属与最终可见结果。源码中的去重 Map、超时和事件名只证明存在防线，不证明当前部署一定使用该版本。

更多设备侧闭环见原 [第 8—10 项经验](../README.md)。
