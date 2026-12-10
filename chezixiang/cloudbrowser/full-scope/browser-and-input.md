# 浏览器、标签与输入：保留真实页面身份

本章为 S/R；路径均属于来源快照。设备几何和触控合批的细节沿用原 [第 4、6—8 项](../README.md)。

## 1. 页面、标签、窗口、采集对象不是同一个 ID

项目分别维护网页 registry、Chrome 标签快照、原生窗口和采集区域。辅助扩展快照带会话实例和递增序号，选择目标变化也要经过接管/校准。

**经验**：不能把“列表第一项”“最近创建的 page”当作当前用户页面。过期快照不得倒退活动标签；原生菜单、弹窗、辅助空白页、后台标签与用户正文页需区分。截图、键盘、文件回填和媒体控制必须指向同一个已核实目标。

核对入口：`browser-page-registry.js`、`browser-tab-state.js`、`browser-tab-bridge.js`、`browser-session.js` 和相关标签/启动测试。

## 2. 阻止多窗口时，直接 close 会丢未保存内容

项目历史中，拖出旧标签形成新窗口后直接关闭新窗口，曾连同旧标签与未提交状态一起丢弃。后续按标签来源处理，把可确认来源的旧标签移回，而非重新导航；来源不明或来源窗口已关时保留内容。

**经验**：限制窗口数不是删除页面的授权。区分新建普通窗口、拖出旧标签、网站 popup 和历史窗口；在 drag-busy 等暂态下有界重试，保留 tab/document 身份、顺序和焦点。真实 Chromium 事件回归也不能替代设备物理拖拽验收。

核对入口：辅助扩展 `chrome-helper-extension/worker.js`、`browser-tab-bridge.js`、`browser-tab-bridge.test.js`、历史审查/标签拖动记录。

## 3. 扩展文件在，worker 也未必属于本次会话

Chrome 会缓存扩展身份、worker 注册和导入脚本。项目用固定、按模式区分的扩展身份，静态代码决定版本，动态会话配置独立提供，并在发现/接管时核对 instance。

**经验**：每次生成随机扩展身份会堆积旧注册；反过来复用身份又可能读到旧参数。不要把会话令牌或实例参数嵌入可长期缓存的 worker 主体。worker 休眠、重启、旧配置、两个启动模式并存都要有测试；清理自身辅助扩展不能删整套网站 Service Worker 数据库。

核对入口：`browser-extension-identities.js`、`browser-tab-bridge.js`、辅助扩展、`deploy/PROFILE_TRANSFER.md` 的扩展生命周期说明。

## 4. 首个网站脚本之前的策略，不能靠页面加载完再补

UA、UA Client Hints、站点缩放与 Screen API 都会影响首请求、首脚本和后续站点分支。项目依赖固定 Playwright/Chromium 内部接口及辅助扩展，在页面/worker 启动阶段协调；失败显示受控提示，并阻止未准备好的网站脚本继续执行。

**经验**：修改 request UA 不代表 `navigator`、Client Hints、独立进程 iframe、service worker 一起一致。对旧导航的迟到结果设 fence；失败需有界恢复，不把永久空白占位页当作完成。

核对入口：`browser-site-policy.js`、`browser-site-rules.js`、`native-page-policy.js`、`server/scripts/patch-playwright-*.js`、首脚本/UA/Screen 与恢复测试。

## 5. Screen API、窗口大小、网页缩放和视频 viewport 独立

加高 GPU 桌面是为了原生菜单和取景，不应让网站以为设备拥有同样大的可见屏幕。横屏比例、网页缩放、渲染倍率、视频编码尺寸和物理画布也不是同一设置。

**经验**：把各层尺寸写进同一份几何契约，但保留各自语义。不能为修复 Screen API 改坏原生全屏边界，也不能把顶层 CSS 媒体查询模拟误报为所有 iframe 都已模拟。放大渲染后编码仍可回到笔屏尺寸，详见 [媒体章](media-and-native.md)。

核对入口：`browser-view-settings.js`、`browser-window-controller.js`、Screen/UA 补丁与测试、`server/src/gpu-display-mode.js`。

## 6. 移动取景区域，通常比移动 Chrome 窗口稳定

当前原生取景方案保持 Chrome 在既定位置，改变采集 buffer 中的行区间；原生菜单使用独立工作区。当前目标被采集端确认后才开放输入，截图与触摸使用同一偏移。

**经验**：移动窗口会触发菜单重定位，改 viewport 会引起网页重排；这些都可能比“取景”产生更多副作用。几何请求带实例、修订、请求 ID 和顺序，最新目标优先；不能拿旧回执解锁当前触控。

核对入口：`browser-window-controller.js`、`browser-work-area.js`、`native-menu-touch.js`、`server/native/moonlight` 的采集适配、窗口/工作区/原生输入测试。

## 7. 网页全屏、浏览器原生全屏和笔屏沉浸模式要分开

项目处理网页全屏、Chrome 原生边界、取景恢复和本地侧栏。近期 B 站相关修改还涉及向特定页面如实报告原生全屏不可用，不能泛化成所有网站的通用脚本。

**经验**：关闭一个站点的原生全屏能力，不等于禁用页面内的网页全屏；不能用强行重置窗口尺寸掩盖状态竞态。切换、网页退出、窗口被外部改变和迟到测量都要校验当前几何版本。

核对入口：`browser-page-fullscreen.js`、`browser-bilibili-fullscreen.js`、`browser-window-controller.js`、相应测试及近期发布记录。历史本地浏览器点验不等于笔上验收。

## 8. 输入成功的证据是匹配的业务结果，不是管道写入

网页触控、原生窗口触控、文本、组合键、长按、焦点和导航有不同语义；队列、epoch、顺序号和目标页面身份共同决定是否可执行。

**经验**：move 可以在约束下合并，接触边界和文本提交不能任意丢弃或自动重发。取消键盘后旧焦点结果不得重新打开输入；暂停/取景调整期间不能点击旧坐标。字符输入要核对 UTF-8 帧长度，不能只按 JS 字符数衡量 IPC 大小。

核对入口：`input-command.js`、`input-dispatcher.js`、`browser-touch-actor.js`、`native-menu-touch.js`、`browser-text-input.js`、`computer-keys.js` 和设备输入会话。纯模拟通过只证明约束逻辑，手指到画面的时延需独立测量。

## 9. 保存站点偏好成功，不等于当前浏览节点已经应用

个人偏好 revision 与官方规则 catalog revision 是两种版本。当前保存必须核对个人 revision；新版请求提供官方版本时再核对 catalog，保留旧请求的兼容边界。中央先保存，再按当前 owner/generation 同步；同步失败可返回 pending，而不是撤销已保存事实。

**经验**：不能用最后写入覆盖另一页面的新设置，也不能把数据库保存成功显示成所有活动页面已刷新。发布官方规则不自动重载运行网页；区分待同步、需重连和显式 apply。偏好分块上传还要绑定 owner、顺序、总长度和有效期；相同索引/相同内容可重试，乱序或不同内容不应覆盖。

核对入口：`control/browser-preferences-service.js`、`browser-preferences-sync.js`、`browser-preference-uploads.js`、`browser-rule-catalog-service.js`、`browser-site-rules.js` 及偏好/规则 HTTP 测试。旧客户端未提供 catalog 版本时，不能宣称它也拥有同样的双版本冲突保护。
