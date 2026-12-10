# 文件、下载与网页入口：结果必须属于当前页面

本章为 S/R。没有读取用户文件、上传网页内容或安装桌面入口；历史真实浏览器测试是 H。

## 1. 固定根目录仍要防止目录被替换

本地文件选择限定允许根，不扫描整个设备。原生层逐级拒绝符号链接和特殊文件，读取前后核对 inode、设备号、大小/修改时间，并创建有界临时快照；页面只见内部 ID，而不是可任意指定的宿主路径。

**经验**：字符串 startsWith 或 realpath 一次不是完整的文件权限边界。检查到使用之间的替换、同名不同文件、目录链接、空文件和文件增长都要覆盖。MIME/扩展名过滤服务选择体验，不等于内容安全检测。

核对入口：`native/src/PhotoLibrary/`、`server/src/file-upload-policy.js`、`device/src/services/file-picker-controller.js`、Favorite 文件及目录替换测试。

## 2. 上传一百 MiB 不应在每层无限复制

项目按块传到所属浏览器 Worker 的受限暂存文件，节点/设备/会话分别限并发、总量和超时；页面回填按具体 frame/input 进行，不向 Chrome 沙箱挂载任意宿主文件。

**经验**：浏览器 API 自带 Buffer 限额不能靠一次巨大 IPC 绕开。网络块、IPC 块、浏览器 FileList 和临时副本都有预算，必须说明最终内存开销；请求长度、总字节数和文件数同时限制。流式传输不代表零内存。

核对入口：`browser-file-transfer.js`、`browser-photo-picker.js`、`server/src/http/file-upload.js`、原生文件上传实现与浏览器文件回填测试。

## 3. 上传完毕、回填完成、网站已提交是三件事

项目把传输与 commit 分开；commit 只接受受控数量等元数据，不接受客户端文件路径。请求属于当时的 session、节点代际、page/frame 和真实 input。

**经验**：节点切换、导航、关闭页面或 input 变更后，旧上传不能回填到新页面。commit 回执丢失时只重试同一个提交，不重新传一遍或触发两次 change。取消应保留网页原有选择；真正的网站提交由网站决定，不能把回填成功描述为业务上传成功。

核对入口：文件/照片请求状态机、`photo-request.js`、`photo-picker-controller.js`、文件 commit/取消/页面失效测试。

## 4. blob/data 下载和普通 URL 下载的授权不同

浏览器内生成的 blob/data 内容不能让词典笔直接访问；项目由当前云端页面读取、受限暂存，再通过认证设备下载。普通站点 HTTP/HTTPS 下载仍会受到原站 Cookie、防盗链和网络条件影响。

**经验**：不要把浏览器权限、站点凭据或任意 URL 交给公共中转。限制单文件、节点总量和有效期，结束/取消/会话关闭时回收；未知来源或不支持的下载给明确提示，不能将“下载任务创建”当作文件已落盘。

核对入口：`browser-downloads.js`、`download-request.js`、`SessionCoordinator` 下载队列、`native/src/FileDownloader/`、设备下载控制器和库。

## 5. 下载索引不是磁盘文件本身

项目将任务、已完成文件索引、原生状态和文件存在性核对分开。异步检查开始后可能有新下载完成；未被本轮检查的文件不能被当作缺失删除。控制器销毁后，迟到初始化、claim/retry/enqueue 也必须失效。

**经验**：状态机应保留失败/取消原因与重试身份，正式用户文件不自动按年龄清除。权限失败、路径错误、网络失败和“未检查”用不同状态表达。局部失败不能把整个列表重置成空。

核对入口：`device/src/services/download-controller.js`、`download-library.js`、`download-task.js`、`native/src/FileDownloader/`、下载并发/销毁回归。

## 6. 截屏要说明截的是哪一层

云端会话 PNG、设备 UI surface、framebuffer/plane 取样有不同内容。项目的网页截屏使用当前服务端会话及采集偏移，经设备保存到受控目录；不包含笔上菜单。

**经验**：截图正确不自动证明触摸正确，反之亦然。临时图像需绑定设备/会话，取消、超时、所有权变化后不能继续公开。保存文件名若使用设备时间，要说明时间偏差。新路径截图与像素/字节核对的设备经验仍适用。

核对入口：`browser-screenshot.js`、`control/screenshot-store.js`、`screenshot-controller.js`、原生 `saveScreenshot/cancelScreenshot`、截图隔离/保存测试。

## 7. 桌面网页入口不一定需要 PWA 安装

当前方案从认证用户的当前网页收集 URL、名称、图标，生成并签名独立桌面入口；保留 hash 路由，复用现有入口身份和安装回执，不在每次启动扫描/安装 Chrome 应用。

**经验**：入口身份绑定设备、所有者 AppID 和 URL，不能让任意 POST 选择另一设备/网址。图标读取也有网络、大小、CORS 和来源约束，失败用本地默认；确认过程中切页/改地址应拒绝旧结果。手动卸载的入口不能被后台自动复活。

核对入口：`browser-web-apps.js`、`control/web-app-service.js`、`control/web-app-icon.js`、`update/web-app-manifest.js`、`device/src/services/web-apps.js`、快捷方式和图标测试。旧 PWA 发现/安装方案属于历史，不是当前默认。

## 8. 第三方网页扩展需要最小权限和可复核补丁

项目有站点视频和音乐桥接扩展集成；上游版本、原包摘要、固定身份/manifest、补丁入口和许可各自记录。统计安装身份不是功能必须，默认选择不能悄悄变成已同意。

**经验**：升级扩展时只对已知原始包应用已验证补丁，未知哈希停止，不直接修改在线文件。网页消息、来源、图标资源与扩展权限要收窄；媒体发现、站点原生控件挂载、蓝牙键与跨标签状态需要对应回归。第三方包集成成功不等于真实账号/音频验收。

核对入口：`bewlycat-extension.js`、`mineradio-extensions.js`、`server/vendor/mineradio-bridge/` 的来源/许可说明、`deploy/extensions/`、扩展/媒体就绪测试。本笔记不复制第三方实现或真实账号数据。
