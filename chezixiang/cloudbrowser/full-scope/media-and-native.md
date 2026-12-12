# 媒体、GPU 与原生层：链路就绪要靠匹配能力

本章为 S/R；历史性能或上线结果均为 H。本轮未运行 GPU、ARM 接收器、真实音频或设备测试。

## 1. 当前协议和旧目录名称不能混为一谈

当前主线横竖屏以 Moonlight 承载媒体和应用输入；早期 WebRTC/WHEP/WHIP/MediaMTX 方案以及仍带旧名字的通用构建缓存不代表当前仍有该回退。

**经验**：升级必须分别核对客户端、节点协议、Sunshine 运行时和原生库能力。有限的版本/能力协商不等于鉴权或传输失败后任意退到旧协议、公开槽位端口或弱认证。缺少要求的音频/输入能力应明确失败。

核对入口：`docs/moonlight-only.md`、`moonlight-publication.js`、`moonlight-gateway.js`、原生 Moonlight descriptor/receiver；旧文档中的固定协议号须与当前实现再核对。

## 2. 共享公网入口仍需要会话路由与防重放

项目把私有 Sunshine 槽位与公开 HTTPS/WSS、共享 UDP 入口分开。路由注册绑定活动票据；数据有会话标识、认证及重放窗口，关闭时移除路由和旧连接。

**经验**：少开端口不等于天然多租户安全。要防止票据撤销后继续转发、旧数据混入新一代连接、WebSocket/UDP 仅一侧清理，以及公开地址与 HTTPS 信任来源混用。连接描述符和密钥不能进入日志或命令行。

核对入口：`server/src/moonlight-gateway.js`、`moonlight-input-bridge.js`、`moonlight-publication.js`、`deploy/MOONLIGHT_SHARED_INGRESS.md` 及 gateway/reconnect 测试。

## 3. GPU 显示、媒体端口和浏览会话需要统一租约

GPU 显示 broker、显示池、槽位分配与私有端口共同服务会话。启动过程中任一层失败，都要按拥有者回收；停止未完成不能把同一资源发给新会话。

**经验**：网络 ready 不代表 NVENC 探针完成，显卡存在不代表该驱动/会话支持所需采集能力。监听端口还可能被系统临时源端口占用；保留端口配置要在锁下合并，不覆盖别的服务。健康检查需核对服务 UID 与实际运行能力。

核对入口：`gpu-display-broker.js`、`gpu-display-pool.js`、`gpu-display-connection.js`、`gpu-health.js`、`moonlight-port-lease.js`、端口保留 helper、broker/发布启动测试。

## 4. 渲染分辨率、采集分辨率和编码分辨率可不同

近期主线允许提高浏览器渲染倍率，同时按设备视频尺寸编码。额外桌面高度用于取景/菜单，不等于设备可见区域。实际 Xorg/驱动还可能限制最大高度，选定竖屏倍率无法分配时需按受控策略回落。

**经验**：提高倍率可能只增加显存与采集成本，不应宣称物理笔屏分辨率提高。NV12 等色度子采样要求正确的偶数边界、stride、源区域和色度对齐；缩放“能解码”不等于颜色正确。能力不足要报告实际输出，不能 UI 仍显示高倍率却静默输出另一尺寸。

核对入口：`browser-view-settings.js`、`gpu-display-mode.js`、`gpu-display-pool.js`、`server/native/moonlight` 的采集/缩放适配及相关测试；近期缩放/色度修复发布记录只是历史证据。

## 5. 在线调码率的 ACK 必须对应实际编码器

项目的自适应策略看持续损失/恢复证据，保留协商上限；支持时在同一连接调整码率，不为调整重建音频和输入。静态网页的低流量/低帧率不直接当成拥塞。

**经验**：改变配置文件不代表 NVENC 已接受重配置，API 没抛错也不是成功。请求与确认带身份，过期结果不能更新当前 UI；失败可停用当前自适应能力而保留已有串流。阈值、FEC、重传、延迟与码率要一起测，不能把某次历史参数当全网最佳值。

核对入口：`device/src/services/adaptive-video-session.js`、`network-status.js`、`frame-rate-policy.js`、`MoonlightPublication.setQuality`、`server/native/moonlight` 的运行时扩展和码率测试。

## 6. RK、CVI、RV1106 不共用同一解码/显示假设

项目包含 RK 的硬解/Wayland 或 DRM 路径、CVI 的软件解码与 framebuffer 合成，以及 RV1106/uClibc、RGB565/TinyALSA 等适配。旋转、偏移、alpha、双缓冲、显示 plane 与音频设备均来自各自 profile/后端能力。

**经验**：不能把固定 plane、固件私有图形函数签名、stride 或 32 位像素格式套到另一型号；“零拷贝”名称或编译成功也不能证明实际缓冲传递没有额外复制。显示/触控/键盘恢复要联合验证。旧库的同名导出不保证 C++ 对象或调用 ABI 相同。

核对入口：`native/src/DeviceIdentity/`、`VideoTransport/`、`KMS_PROFILE.md`、`native/toolchain/`、显示/合成/恢复测试；基础例子见原第 1、4、5 项经验。

## 7. 原生网络线程不直接调用 UI，IPC 也要背压

接收器使用各自线程/进程和事件循环派发结果。队列有边界、唤醒与代际检查；部分状态写失败不能把后续 JSON 接到残片后继续消费。

**经验**：把高频网络回调转到拥有 UI 的线程；取消/重配/关闭先移除回调源，再释放对象。区分异步事件唤醒与高频空轮询，保留有界 watchdog。子进程退出、父进程退出、FD 失效和堵塞写入都要独立验证，不能仅因主窗口消失就说接收器已回收。

核对入口：`MoonlightSoftReceiver.cpp`、RK receiver/player、`InputResult.hpp` 等输入结果桥接、`VideoProcess`、原生恢复/输入结果/信任测试。

**Promise 不保证取消能抢先执行（S/R）**：来源快照随附 SDK 的 `JQAsyncSchedule` 默认按模块投递到 named-thread FIFO；`native/src/JSAPI.cpp` 把这些接口归入同一模块，`PhotoLibrary/JSPhotoLibrary.cpp` 的 image/upload/close/cancelScreenshot 等又都以 Promise 方法导出。未见该模块覆盖调度时，取消可能排在正在阻塞的工作之后，不能把 C++ 测试线程中可并发 close 当作 JSAPI 可及时取消的证据。迁移建议是使用短小、独立的取消标记通道，将耗时工作放入有界 worker，并让取消/控制路径与其隔离，再验证实际链接固件的调度和取消时延；本轮没有固件复现。默认调度与 FIFO 的核对入口为 `native/iot-miniapp-sdk/include/jqutil_v2/JQAsyncSchedule.h`、`native/iot-miniapp-sdk/src/jqutil_v2/JQAsyncSchedule.cpp`、`JQNamedThread.cpp`。

## 8. 静音、输出路由、后台音频是三个状态

项目区分扬声器禁用策略、蓝牙/有线连接与选中路由、静音、视频暂停和后台播放。静音前移到解码输入，支持时才抑制上游编码；恢复不能播放积压旧音频。

**经验**：蓝牙“已配对/已连接”不代表当前音频已路由；不知旧系统状态时不能猜一个值恢复。切换耳机、暂停/恢复、系统键盘打断与回到前台都需要检查资源与时序。CPU 下降、USB 充电电流和电池续航改善是不同证据。

核对入口：`device/AUDIO_OUTPUT_POLICY.md`、音频输出/后台服务、`native/src/BluetoothAudio/`、接收器静音与功耗相关实现。历史 AAC/延迟方案不自动代表当前蓝牙栈和所有固件已验收。

## 9. 网络诊断不能变成任意发包器，也不是视频带宽承诺

项目的独立 UDP 诊断使用服务端固定的速率、包长、时长和总预算；租约绑定设备/来源地址，认证后锁定 peer，限制重放、回显和并发。事件循环停顿后不追赶式突发补发。控制端测试授权不选择浏览节点或迁移用户资料。

**经验**：不能让客户端指定目标地址或无限增大发包量；丢包要区分线路、收发失败、调度停顿和样本不足。低 RTT 或限定低速样本稳定，不证明更高视频码率、解码、音质和手感都稳定。取消、离页和过期必须释放租约，结果只能由拥有者读取。

核对入口：`server/src/network-probe.js`、`ClusterService.networkTest`、`device/src/services/network-test.js`、原生网络探测与对应测试。本轮相关 Node 测试使用模拟发送，没有向真实节点发起带宽测试。
