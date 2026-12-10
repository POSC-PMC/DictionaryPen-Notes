# 安全与网络：每一层要约束真实流量

本章为 S/R；历史网络事故只用于解释取舍。没有在本轮探测生产内网、元数据接口或修改防火墙。

## 1. 浏览器不是受信任的服务端组件

项目使用低权限服务账户、Chromium 自身 sandbox、每会话命名空间、受限挂载、网络代理/规则以及 cgroup 资源预算。页面、浏览器扩展、原生输入助手、媒体进程和控制面不应共用无边界权限。

**经验**：一层隔离失败不能静默改成无沙箱运行。GPU、字体、音频 socket、资料和缓存需要逐项授权挂载，而不是为“能启动”把宿主根目录或整个配置目录开放。命名空间里的 root 也不应拥有外层网络规则修改权。

核对入口：`server/src/security/browser-sandbox.js`、`browser-sandbox-runtime.js`、`browser-cgroups.js`、`browser-extension-paths.js`、`server/scripts/preflight.js`。

## 2. 允许公网，不能只检查 URL 文本

应用 URL 校验、代理连接和网络规则共用地址分类。普通策略拒绝私有/回环/保留地址及混合公网/私网 DNS 结果；代理连接已验证的数值地址，而不是校验后再任意解析一次。

**经验**：域名、IPv4/IPv6、特殊编码、重定向和 DNS 变化都要纳入边界。应用层缓存“该域名曾经安全”不能代替实际连接层的检查。公网 TCP 端口政策也不能混同于内网访问权限。

核对入口：`security/address-ranges.json`、`address-policy.js`、`network-policy.js`、`browser-egress.js`、`browser-egress-connection.js`、`browser-network-policy.js` 及网络策略/出站测试。

## 3. root shell 的 curl 成功，不能证明浏览器网络正常

宿主规则按服务 UID 和具体路径生效；浏览器会话还有自己的命名空间和代理。规则模板、持久配置和活动内核规则可能不一致。

**经验**：验收应以实际服务身份、普通隔离会话分别验证公网和负向目的地；对每个注册节点重复，而不是只检查主控。更新某类地址集合只做受管增量事务，保留原规则和回退；不要 flush 整张表连带破坏媒体/RPC/其他服务。

核对入口：`deploy/BROWSER_NETWORK.md`、`deploy/public-network-policy.py`、`deploy/cloudbrowser-egress.nft`、相应 Python 测试。

## 4. 明确例外必须来自认证身份与服务器配置

项目允许按服务端登记的设备 UUID 设置特定网络例外，并要求相应 cgroup/隔离条件；不是按用户名、SKU 或客户端请求参数放开限制。

**经验**：私网例外扩大到宿主/元数据等目标时属于高风险授权，不能伪装成一般兼容性修复。记录具体范围、关联身份、应用方式和撤销步骤；例外仍不取消网站认证、证书、同源和其他隔离。

核对入口：`security/device-network-access.js`、`deploy/prepare-network-exceptions.py`、`test-network-exceptions.py`、设备网络权限测试。本文不提供真实例外名单或连接参数。

## 5. TLS 异常不能通过自动转 HTTP“修好”

设备下载/更新、节点 RPC、资料直传和支付等路径的信任来源不同。项目的受控传输使用配置来源、证书校验或明确的 pin，并限制重定向；网页本身允许访问 HTTP，不意味着带认证的 API 可降级。

**经验**：先区分设备时间、CA、SNI、代理、路径 MTU 和服务端协议。可选 MSS 修复只能来自抓包证据，限定 UID/接口/方向；它不授予新目的地访问，也不应该施加到健康节点。pin 不匹配可以退回另一个已认证通道，不能关闭校验。

核对入口：原生下载/更新信任实现、`deploy/PROFILE_TRANSFER.md`、`deploy/prepare-browser-tls-mss.py`、TLS 与直传测试。

## 6. 主密钥、摘要和字段加密各自解决不同问题

来源实现按用途/记录上下文派生密钥，字段加密使用认证加密；可匹配身份/令牌使用带用途的摘要，主密钥可要求必须已存在。

**经验**：备份数据却丢主密钥不构成可恢复备份；丢失生产密钥时自动生成新密钥会使旧数据不可读。加密字段存在也不等于浏览器 runtime 已静态加密，Cookie/profile 目录必须单独描述。上下文绑定用于防止密文被挪到另一条记录，不是全系统防泄漏证明。

核对入口：`server/src/storage/crypto-store.js`、`profile-store.js`、`control/log-service.js`、存储测试。不要把实际密钥、令牌或完整密文记录贴进文档。

## 7. 登录校验期间状态也会变化

密码哈希校验会让出执行。项目在事务中用最新失败次数更新锁定，并在校验成功后重新检查锁定；CSRF 从会话稳定派生，避免另一个管理标签页刷新后让旧标签页失效。

**经验**：不能用 await 前读到的账号状态无条件发会话。管理员 Cookie、CSRF、绝对/空闲期限与设备令牌是不同体系；所有写操作、上传和高权限详情都需要统一校验。错误返回不应暴露账号是否存在或日志中的秘密。

核对入口：`server/src/admin/admin-service.js`、`control/admin-routes.js`、管理员/捐赠 HTTP 测试、`admin/src/api.js`。

## 8. 能看到公开元数据，不等于可以执行敏感操作

媒体票据、输入连接、资料迁移、文件上传、截图、订单查看和管理会话各有所属实体、版本/代际、有效期和撤销条件。异步转发后还要重新核验归属。

**经验**：校验不能只在入口做一次；节点切换、冻结/禁用、资料清理和注销过程中，旧请求也必须失效。认证失败不能触发弱化认证或换旧协议的“兼容回退”。默认只返回必要字段，查看完整敏感记录单独授权并留痕。

核对入口：`control/session-coordinator.js`、`cluster/node-access-service.js`、`moonlight-gateway.js`、文件/截图服务及票据、跨设备、撤销测试。没有动态测试和部署检查时，只能说明源码约束，不宣称线上已安全。
