# 集群、资料与存储：先持久化决定，再改变所有权

本章为 S/R。历史迁移/清理记录用于解释协议，不是本轮生产演练；没有读取真实浏览资料或修改数据库。

## 1. 中央登记所有权，节点必须执行 fence

控制面维护资料 owner、迁移任务和递增 generation；节点认证、租约和任务都绑定对应身份。节点状态过期、正在启动/恢复或代际不明确时，不能贸然清理或接管。

**经验**：单个分布式锁不够，迟到 RPC 也要在接收端被旧 generation 拒绝。不能在目标导入尚未成功时提交 owner，不能因为来源暂时离线就把旧快照认作最新资料。业务可见“快速迁移”也不得泄漏节点内网、pin 或 ticket。

核对入口：`server/src/cluster/cluster-service.js`、`node-agent.js`、`node-access-service.js`、`schema.js`、迁移/节点认证测试。

## 2. 资料迁移不是一条长时间 HTTP 请求

当前迁移把导出、传输 checkpoint、异步 import-start/status、目标槽位续租和最终归属提交拆开。控制端重启或轮询中断后恢复同一任务，不重复导出更旧的副本。

**经验**：请求超时和任务失败分离。开始响应丢失时，先查询同一任务，而不是再执行一次破坏性导入；实际失败保留来源归属。进度包含重试/停机时长时要说明，不能把任务年龄伪装成每阶段实测耗时。

核对入口：`ClusterService.migrate/restoreProfile/commitOwner`、`node-agent.js`、`docs/cluster-profile-migration.md`、集群恢复测试。

## 3. 加密 archive 仍需路径和每个文件完整性校验

项目对 archive 做总量、格式、大小/摘要和认证加密检查；恢复时限制相对路径、拒绝符号链接/特殊节点，逐文件检查摘要。浏览器锁未释放不能导出，宿主本地 socket/挂载等会话目录不当作用户资料打包。

**经验**：合法密文不自动等于安全文件树，可信来源也可能包含危险路径。先在独立目录完整验证并持久化文件/目录，写 durable `.ready`；随后将旧 runtime 移到 `.previous`，将验证过的 staging 安装为 runtime，并同步相关目录，最后才持久化 `.imported`、报告完成。恢复分支同样先确认已安装树和 fence；不能在安装交换前写完成标记，否则重试可能提前返回成功。断点、每次 rename 后崩溃和原目录冲突都要能恢复。

核对入口：`cluster/profile-transfer.js`、节点导入实现、`storage/profile-store.js` 及真实临时目录/校验失败测试。

## 4. 直接节点传输只能优化通道，不能绕过中央授权

项目可让兼容节点用短期只读导出票据直传，中央仍掌握 admission、fencing、密钥、checkpoint 和归属。对端来自显式配置；发送 bearer 之前核对证书 pin，不跟随重定向。

**经验**：网络/peer 失败可从已确认 offset 回到受认证 relay；磁盘、完整性、fence 失败不应被当作网络问题悄悄绕过。对端读取接口不携带节点主密钥或 archive 解密密钥；证书轮换要更新 pin，不关闭 TLS 验证。

核对入口：`cluster/direct-profile-transfer.js`、`deploy/PROFILE_TRANSFER.md`、`deploy/profile-transfer-network.js`、直传/断点测试。

## 5. 自动资料回收必须处理“删除途中续费”

早期方案先停止再直接 clear，已发送的远端删除无法被中央续费取消；历史曾保护性暂停。当前实现要求所有参与节点支持可恢复回收：先暂存，再由中央在事务中复核会员 revision、到期、策略、owner/generation 和参与节点，持久化提交或撤销。

**经验**：提交前变化要恢复暂存；提交后续费是新生命周期，迟到删除只能触及旧任务目录。旧协议/离线节点要延后，不能降级直接删除。未决任务、提交/撤销日志不是可随意删的缓存；回滚数据库时也要与节点持久决定一致。

核对入口：`cluster/profile-retention.js`、`node-profile-cleanup.js`、`profile-retention-schema.js`、`control/profile-retention.js`、集群回收与重启竞态测试。

## 6. SQLite 事务原子性与断电持久性不是一回事

项目对关键清理/权益阻断决定显式提高同步级别并恢复原模式；其他日常写入有不同吞吐取舍。schema 迁移与数据语义、节点协议共同演进。

**经验**：不能把事务提交简单等同于物理断电已验证。需要在故障前后保持权威决定、幂等标记和恢复材料。旧程序拒绝新 schema 时，不可为启动而直接抹掉版本号、覆盖旧数据库或删除未决任务。

核对入口：`server/src/storage/database.js`、迁移文件、`ClusterProfileRetention.durableTransaction`、`control/browser-profile-clear.js`、schema/持久写失败测试。

## 7. Cookie、cache、恢复副本和正式下载不是同类垃圾

当前浏览器 runtime 保存网站登录和站点资料，不因数据库字段使用 AES 就自动获得应用层磁盘加密。浏览器缓存有独立策略；迁移 latest failed recovery、活动任务、当前发布目标、未解决安全记录和用户正式下载均需保护。

**经验**：清理“超过 N 天”之前先核对归属、活动状态、PID/UID、链接和恢复必要性。扫描要分页且公平，离线前几个候选不能永远堵住后续任务。SQLite 删除行只释放可复用页，不承诺文件立刻缩小；不要为缩小文件随意在线执行阻塞式维护。

核对入口：`storage/record-maintenance.js`、`browser-cache-maintenance.js`、`cluster.cleanupTransfers`、`native/src/Storage/AbandonedFiles.hpp`、`docs/storage-retention.md`。

## 8. 日志轮转、备份和报告也有一致性协议

持有写 FD 的子进程可能继续写旧 inode；项目采用有界尾段保留和截短，避免简单 rename 后继续写入已删除文件。备份接收有自身锁、临时文件和补扫；容量报告是只读预览，不直接删除正式版本。

**经验**：备份需同时保留密钥、SQLite 一致性与集群决定；“复制了开发树”不叫设备/生产快照。清理备份前核对当前链接、mount、依赖消费者和回滚版本。运行中的日志/storage 先做快照，不能把半写文件作为故障证据。

核对入口：`deploy/server-release/`、备份服务、`deploy/storage-report.py`、`server/scripts/storage-report.js`、原生日志/存储维护实现与测试。保留天数是版本化产品/运维配置，不作法律保存期限承诺。
