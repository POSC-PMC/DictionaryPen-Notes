# 设备应用与键盘：把高频状态和持久状态分开

本章为 S/R；布局、图片图标、原生显示、系统键盘返回和有界日志的基础问题见原 [13 主题](../README.md)。

## 1. app 级资源不能随着 page 复用而重复创建

项目有应用运行时、页面基类、导航 adapter 和独立控制器。应用持有浏览会话、下载、后台音频等长生命周期资源；页面集中跟踪订阅、timeout、interval 并在卸载时回收。

**经验**：页面返回、重新显示、实例复用和彻底销毁要分别建模。onShow 早于订阅发生时，单靠一次事件会丢状态，应能读取当前活动状态。关闭页面不能意外销毁应用级任务；销毁后异步初始化也不能重新订阅。

核对入口：`device/src/runtime/`、`device/src/base-page.js`、`app-lifecycle.js`、`navigation-adapter.js`、`falcon-navigation-driver.js`、`download-controller.js` 及生命周期测试。

**清掉 timer，不等于结束等待（S/R）**：来源快照 `3b0b4910` 的 `ResourcePage.sleep` 依赖页面 timer 完成；`release` 清掉 timer，`onUnload` 调用 `release`，却没有结算对应 Promise。因此若卸载先发生，等待可能一直 pending，后续 `finally` 也不会执行。这里是静态反例，本轮未在设备复现。

相邻正例是 `installer/src/services/installer-controller.js` 的 `sleep/invalidate`：取消 timer 时也调用 `pending.finish`，等待恢复后再核对 generation；`device/src/services/browser-view-session.js` 的 `_clearTimer` 同样同时唤醒等待。迁移到 SDK 时应明确终止契约：页面卸载后的 `sleep` 可用 `ECLOSED` 拒绝，业务取消后正常返回则必须先核对代际再继续，二者不能混用。页面创建的动画帧回调也要纳入所有权和卸载取消，不能只回收 timeout/interval。

## 2. 不支持某能力，应在目标包和状态机中真正移除

RK、CVI、RV1106 有不同 ABI、显示、解码、音频和键盘能力。项目分目标配置，并把系统键盘宿主替换、原生库与动态 chunk 纳入打包策略。

**经验**：隐藏按钮不等于移除依赖。缺少某原生 API、库或资源时，入口静态加载也可能让整页失败。能力过滤要同时作用于页面、启动技巧、包依赖和对应测试，不能只按营销型号散落 if 判断。

核对入口：`device/targets/`、`app-target.js`、`scripts/build-device-target.mjs`、`keyboard-bundle-policy.cjs`、目标/懒加载测试。

## 3. Rime 引擎可复用，编辑会话必须隔离

自定义键盘按需加载，引擎准备与具体编辑会话分开；完成、取消、切换布局和销毁会使旧提交/候选回调失效。系统键盘另有原生完成时序。

**经验**：启动期间输入的字母要按顺序重放一次，不能丢失或重复；按空格、删除、回车与原生提交互相等待时，要明确谁拥有当前 composition。关闭编辑器时清理其会话，不必为了省事重建整个引擎。

核对入口：`device/src/components/loli-keyboard-host.vue`、`device/src/services/text-input-session.js`、`device/src/vendor/loli/`、`native/keyboard/`、键盘准备/提交/取消测试。

**系统完成事件的正例（S/R）**：同一来源快照的 `TextInputSession.forward` 先离开 native signal 栈，在排队回调中核对 UUID/generation，再关闭原生编辑器，最后分发业务完成事件；`closeSystemTextEdit` 在 native close 前清身份，以拒绝同步重入。不能仅将完成回调包装成 Promise 后，等网络业务结束才关闭 IME；应用仍可能被系统编辑器暂停。迁移时分别测试同步完成、native close 重入、重复/迟到完成、取消与关闭失败，保留用户已确认结果。具体生命周期边界沿用原 [第 7 项](../README.md#7-系统键盘返回后卡住替换组件也要保留生命周期契约)。

## 4. 字符数、UTF-16 偏移和像素宽度不是一回事

项目的编辑器处理中文、代理对、遮罩文本、比例字体和换行；光标命中与纵向移动依据实际测量，而不是向字符串补空格来模拟排版。

**经验**：截断/删除不能切开代理对；选区偏移要与实际字符串表示一致，不能随意把 code point 索引当 UTF-16 offset。原生测字批量、串行、有上限、缓存有界，失败仅有限重试；主题/字体/会话改变后拒绝旧测量结果。

这不等于已实现所有 Unicode 字素簇和全部输入法兼容。支持范围要靠针对性样例与目标字体验证，不能因“emoji 不渲染”而忽略字符串里仍可能出现代理对。

核对入口：Loli 编辑器、测字/布局服务、`native/keyboard/Spell`、`device/test/loli-keyboard.test.js` 的字符边界、测量和缓存用例。

**网络字节不能逐字节当字符（S/R）**：来源快照的 `device/src/services/cloud-api.js` 中，`decodeBody` 对 `ArrayBuffer` 使用逐字节字符转换，这不是 UTF-8 解码；ASCII 正常不能证明中文、补充平面字符或 JSON 文本正确。整段字节作为函数实参还可能触及参数数量限制，异常后转成普通对象字符串也不能恢复正文。此处仅报告静态反例，不代表所有 HTTP 桥都返回同一类型。SDK 应先区分字符串、对象、`ArrayBuffer` 和带偏移/长度的视图，按桥接契约选择 UTF-8 解码并明确非法/截断序列策略；验证中文、四字节序列、无效序列、子视图和较大响应，不以 ASCII JSON 单例作为充分证据。

## 5. 密码保护应覆盖学习、日志、剪贴板和布局

项目对密码/私密字段限制学习、复制、候选与布局，保留明确授权的已有剪贴板粘贴；显示明文开关和布局状态在新会话重置。

**经验**：只把文字画成圆点远远不够。不能把密码提交给词库、共享剪贴板、历史记录、测字节点或诊断日志。遮罩显示仍需维持正确的字符/光标映射；从普通字段切到私密字段后，旧异步结果也要失效。

核对入口：Loli 密码/未知私密字段分支、键盘宿主、`loli-clipboard-store.js`、密码和隐私输入测试。

## 6. 剪贴板条目不应按显示索引删除

共享剪贴板可能被另一页或后台同步更新。项目按条目内容/稳定身份校验，原生层原子写入，删除与粘贴有独立命中区；轮询只在必要界面活动。

**经验**：同长度替换也可能改变内容，不能只比较数量。失败读/删不应把旧数据当成功，不能在删除按钮事件里顺便粘贴，也不能依赖完整 DOM 的冒泡方法。异步加载和写队列要串行并检查当前会话。

核对入口：`clipboard-sync.js`、`loli-clipboard-store.js`、`native/keyboard/ClipboardStore.h`、`SharedClipboardFile.h`、剪贴板并发/失败测试。

## 7. 存储接口形状与“读失败”要显式区分

设备 storage 可能返回字符串或包含 data/value 的对象；项目有兼容层，也有供输出策略等关键配置使用的严格读取路径。原生存储和 JS 页面生命周期不同。

**经验**：缺失配置、错误响应、读失败与用户明确关闭不是同一值。关系到扬声器/隐私的开关不能因读取错误默认为放开。保存重要记录后读回确认；频繁显示状态放内存，不把轮询文件当通用响应式通道。

核对入口：`falcon-storage.js`、`native/src/Storage/KeyValueStore.cpp`、`audio-output-policy.js`、存储/音频输出测试。**人工或应用外直接改写 storage 文件前**应退出应用并备份；正常应用内存储 API 写入遵循自身并发/持久化契约，不要求每次退出应用。

## 8. 条款、年龄类别和启动技巧也是版本化契约

项目的本地同意记录绑定文档版本，检查时间与字段，写入后读回；未保存成功不继续联网。启动技巧按能力提供长/短文案，并随用户可见功能、限制和入口改变更新。

**经验**：不必为简单年龄分类收集完整生日；勾选 UI、本地记录、服务器授权和法律合规是不同证据。旧监护审批设计文档不能覆盖当前自述确认流程。文案也会过时，必须跟功能一起审查；不能承诺未完成的退款、隐私或硬件能力。

核对入口：`legal-consent.js`、`device/src/legal/documents.json`、`startup-tips.js`、`startup-settings.js`、同意/启动技巧测试。这里仅记录产品工程边界，不作法律合规认证。
