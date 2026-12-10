# S7P 实机观察：ABI、QuickJS 字节码与透明截图

观测日期：2026-12-04；整理日期：2026-12-05。

## 适用范围与验证口径

本文记录一次 S7P 设备上的 SDK 适配尝试。型号名称沿用本次设备的称呼，适用范围绑定到 **`OVERHEAD_Y08_SKU_CHN_PLUS`** 及下列运行时指纹；没有独立确认营销型号、SoC 或固件版本，不能推广到所有 S7P、S7 Pro 或其它 SKU。

- **真机观测**：设备系统查询、真实运行库探针、安装命令响应、进程映射及截图文件检查。
- **仅离线验证**：交叉编译、ELF 检查、应用打包。
- **未验证**：原生函数的真实返回、应用模块执行、有效页面显示和完整 SDK 兼容性。

这是阶段性经验，不是适配完成声明。跨平台资料中的 `s7pro` QEMU 环境也不等于本文的物理设备。

### 文档复核边界（2026-12-10）

本轮只重新检查本地留存的历史 PNG、测试包/ELF、当时的设备记录及对应版本的上游 QuickJS 源码，没有重新连接设备。留存 PNG 的尺寸、RGBA 模式与四通道全零结果再次核对一致；历史包的字节码首字节、ARM32 hard-float ELF 标记也与下文相符。安装/启动响应和运行库探针输出仍属于当时记录，不是本轮重跑结果；有效页面、原生函数返回和 `captureFB` 像素仍未新增验收。

本页与 [同目录 PenPM 记录](README.md) 是不同任务的证据，不能因 SKU 相同便补填相同固件版本或混用安装/未安装结论。

## 1. 不要只凭机型名或 `uname` 选择工具链

### 本次真机指纹

| 项目 | 观测结果 | 核对位置或方法 |
|---|---|---|
| SKU | `OVERHEAD_Y08_SKU_CHN_PLUS` | `yd_misc_info_tool -r YD_LINUX_SKU_ID -t string` |
| 系统 | Buildroot 2021.05-rc3，Linux 5.10.4，`armv7l` | `/etc/os-release`、`uname -a` |
| 小程序宿主 | `/usr/bin/miniapp`，ELF32、小端、ARM EABI5、hard-float | `file`，以及宿主/运行库的 ELF 检查 |
| 动态加载器 | `/lib/ld-linux-armhf.so.3`，指向 `ld-2.33.so` | ELF interpreter、设备符号链接 |
| libc | glibc 2.33 | `/lib/libc.so.6` 指向 `libc-2.33.so` |
| C++ 运行库 | `libstdc++.so.6.0.28` | `/usr/lib/libstdc++.so.6` |
| QuickJS 运行库 | `/usr/lib/libquickjs.so`，含 `2020-07-05` 版本标识 | 运行库字符串及下文独立探针 |

只读查询示例：

```sh
uname -a
yd_misc_info_tool -r YD_LINUX_SKU_ID -t string
file /usr/bin/miniapp
ls -l /lib/ld-linux-armhf.so.3 /lib/libc.so.6 /usr/lib/libstdc++.so.6
```

设备不一定有 `readelf`。需要在 PC 检查 ELF 时，应先复制所需库到独立目录，不执行下载的设备二进制；同时检查 ELF 位数、端序、ARM 浮点 ABI、动态依赖及符号版本，而不是只看内核架构。

### 本次离线构建不代表全平台兼容

本次 SDK 的候选目标名为 `cvi`，使用 Zig 的 `arm-linux-gnueabihf.2.23` 目标和 QuickJS 2020-07-05 头文件，成功构建最小 C++23 原生 `helloworld` 模块。静态检查结果是 ARMv7、ELF32、小端、EABI5 hard-float，仅依赖 `libc.so.6`、`libdl.so.2`，本次版本化导入均为 `GLIBC_2.4`。

注意：

- 目标串里的 `2.23` 不是设备 glibc 版本；本次设备观测值是 **2.33**。
- `cvi` 是该 SDK 的构建目标名，不能直接与其它资料的 `cvis` 标签或某个 SoC 等同。
- 上述依赖只针对这个最小模块，不保证其它 feature、C++ 标准库或其它 QuickJS 头文件也兼容。
- 编译、链接和 ELF 检查通过，均不等于宿主已经成功调用原生函数。

## 2. QuickJS 日期、导出符号和字节码执行是三种证据

### 真实运行库接受版本 1，不接受版本 2

本次用设备端独立进程加载实际 `/usr/lib/libquickjs.so`，创建自己的运行时/上下文，再调用 `JS_ReadObject`。没有在这个探针里执行应用模块。

最小版本探针使用三个字节：版本号、零个 atom、空值标签；针对该版 QuickJS 的核心调用是：

```c
const uint8_t bytes[] = { version, 0, 1 }; /* version 分别取 1、2 */
JSValue result = JS_ReadObject(ctx, bytes, sizeof(bytes), JS_READ_OBJ_BYTECODE);
```

本次受控探针的结果：

```text
bytecode-version=1 accepted
bytecode-version=2 rejected: SyntaxError: invalid version (2 expected=1)
installed-module deserialized, tag=-3
```

最后一行针对本次测试应用的 `app.js.bin`，表示成功反序列化为模块，**没有调用 `JS_EvalFunction`，不能据此认定模块、页面或原生函数已执行**。

QuickJS 2020-07-05 源码 `quickjs.c` 的字节码版本检查还区分 `CONFIG_BIGNUM` 和端序。本次包的首字节为 `0x01`，打包配置 `bigNum: false` 保持不变。不要只看到相同日期就认为任意字节码配置可以互换。

### 有 BigInt 符号，不等于启用了对应能力

运行库中可以找到 `JS_NewBigInt64` 以及 `bf_*` 名称。但该版上游 `quickjs.c` 在未启用 `CONFIG_BIGNUM` 时仍有 `JS_NewBigInt64` 的“不支持”实现。因此：

> 符号名存在不能代替能力调用；字节码读取成功也不能代替执行验证。

独立加载运行库时，还遇到过缺少厂商日志库的 `dlopen` 错误。后来只读取宿主环境中的 `LD_LIBRARY_PATH` 字段，并为探针进程设置所需库目录后，才成功运行。没有修改系统环境或替换共享库；不要输出整份进程环境，以免泄露凭据。

## 3. `capture` 返回成功，仍可能只得到透明空帧

### 本次文件观测

| 接口/位置 | 文件结果 | 能证明什么 |
|---|---|---|
| `miniapp_cli capture` | PNG，`1020×240`，RGBA 四通道全部为零 | 只得到空帧；不能据此认定物理屏幕黑屏或应用未执行 |
| `miniapp_cli captureFB` | 设备端生成 PNG，`240×2040` | 已确认文件类型与尺寸；本次因连接中断未拉回像素，不能宣称它已验证真实画面 |
| `/sys/class/graphics/fb0` | `cvifb`；virtual size `240,2040`；32 bpp；stride 960 | 是帧缓冲信息，不是已确认的 Falcon 逻辑视口或触摸坐标系 |

首张 `capture` 图像在预览里看起来是黑色，但在 PC 检查后得到：

```text
mode: RGBA
extrema: ((0, 0), (0, 0), (0, 0), (0, 0))
```

最初的“黑屏”判断因此被纠正为“截图接口返回全透明空帧，真实渲染状态未知”。不能在这个证据上继续推导 JS 崩溃、模块调用失败或分辨率错误。

有 Pillow 的 PC 环境可这样检查下载文件；使用 `-I` 避免从数据目录加载同名模块：

```sh
python -I - "$PNG_PATH" <<'PY'
import sys
from PIL import Image
with Image.open(sys.argv[1]) as image:
    print(image.size, image.mode, image.getextrema())
PY
```

### 截图排查顺序

1. 每次使用新的路径，不覆盖同名文件；保留原始帧。
2. 先看文件类型、实际宽高、通道和像素极值，再看预览。
3. 空帧、完全相同的帧、真实未变化的 UI 是不同情况；必要时做字节级比较，不能只依赖视觉描述。
4. 本次尚未完成 `captureFB` 的读取和帧间比较，也没有已验证的旋转、裁剪或触摸映射矩阵。
5. 不能把 `240×2040` 当作逻辑高度，不能照搬其它型号的屏幕/触控方向。

设备端写截图的示例（每次更换目录后缀；`mkdir` 失败则不继续）：

```sh
RUN_DIR=/tmp/s7p-capture-001
mkdir "$RUN_DIR" &&
  miniapp_cli capture "$RUN_DIR/window.png" &&
  miniapp_cli captureFB "$RUN_DIR/framebuffer.png"
```

## 4. 把安装、装载、读取和执行分开验收

本次先确认独立测试 appid 不与已有目录、包清单冲突，再执行安装和启动。两条命令都返回 `ret: 0`；启动语法为 `miniapp_cli start <appid> index`，**没有插入 `--` 分隔参数**。这里只记录该次命令响应，不推广为所有固件的启动行为。

| 层级 | 本次证据 | 不能替代的下一层证据 |
|---|---|---|
| 安装/启动命令 | `ret: 0` | 页面、原生函数是否运行 |
| 原生库装载 | 本次 `.so` 出现在宿主 `/proc/<pid>/maps` | 模块注册、导入、函数返回是否成功 |
| 名称可见 | 固件库中可找到 `registerCModuleLoader` 名称；构建库导出 `custom_init_jsapis` | 实际解析、回调和 C ABI 兼容 |
| 字节码读取 | 真实运行库反序列化为模块 | 模块求值、应用生命周期、渲染 |
| 业务结果/画面 | **未取得原生函数返回或有效页面图像** | 不能签署 SDK 适配完成 |

安装目录观测为 `/userdisk/secondary/miniapp/data/mini_app/pkg/<appid>/a/`。安装器还为库文件名增加了数字后缀；不要假设安装后 basename 与包内完全一致，或把 `a` 永久当成活动目录。

页面如果静态导入原生模块，导入/链接阶段就失败时，`mounted()` 中的 `try/catch` 尚未执行。反过来，没有看到 `console.log` 也不单独证明 JS 没有执行：还要排查日志路由、级别和截图本身。

## 5. 日志、资源信息与操作边界

- 从当前宿主的 `/proc/<pid>/fd/1`、`fd/2` 重新定位日志；不要固定 PID、日期文件名，也不要拉取其它应用的无关内容。
- 运行中的日志先在设备端复制为独立快照再拉回，避免截断或不一致。本次实际采用了快照；公开记录只保留必要结论，不附完整日志。
- 动态加载记录被打印为 ERROR 级别，不单独证明 `dlopen` 失败；应与进程映射、函数返回交叉核对。
- 本次资源目录的 `env.json` 为空对象，不代表运行时 `$falcon.env` 必为空，更不能据此补写另一型号的宽高或能力。
- 测试安装、包登记和临时文件都是真实写入；断线后未确认退出/清理，就如实保留为待办，不能声称设备“零写入”。
- SSH 曾在 TCP 可连接时不返回 banner，导致后续证据未取回。这只是本次连接现象，**未确定根因，不应归因于 S7P、测试应用或某种休眠机制**。
- 重连后先只读复核设备身份、测试 appid 归属和已有证据，再决定是否继续写操作。不要为了恢复界面杀宿主、重装已有应用或改写 storage。

## 6. 仍未验证

本次没有得到 `helloworld target: cvi` 的真实函数返回，没有有效页面图像，也未核实固件版本、Falcon 逻辑宽高、触摸映射和其它业务能力。文本源码对照包只在 PC 构建，未能上传/安装；不能把它列为通过的排查步骤。

恢复后应先取回已有 `captureFB` 和日志，确认真实画面，再决定是否需要保持源码和 BigNum 配置不变、仅切换是否预编译的对照实验。设备重启或人工操作后，还须重新核对测试残留，不能依赖旧现场。

## 相关资料

- [本仓库的跨平台经验总结](../../wanfeng74/全平台/词典笔开发经验总结.md)：其中机型矩阵、模拟器与物理设备证据应分开使用。
- [Cloudpan 资源索引](https://github.com/penosext/Cloudpan)
- [miniapp 样例](https://github.com/penosext/miniapp)
- [QuickJS 2020-07-05 源码包](https://bellard.org/quickjs/quickjs-2020-07-05.tar.xz)：字节码格式、构建配置和内部标签必须按对应版本核对，不能把本次探针字节当成通用格式；不要使用官网当前版本替代旧版本核对。
