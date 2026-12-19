# 有道 X5（CV1826）原生模块 / 小程序 SDK 生成与实测

**[下载后从这里构建：共享 SDK 源码与使用说明](kit/README.md)**。仓内版提供 L1 模块、QuickJS 头、页面和构建部署脚本。下文为初版实验记录，大小与版本以各轮实际产物为准。

> 环境：2026-12-19，真机一台 CV1826 词典笔（序列号不公开），root + adb，
> Windows 主机（zig 0.13.0 / Python 3.14 / platform-tools adb）。
> 结论口径：**真机实测** / **仅离线跑通** / **未验证**，逐条标注，不混写。

## 1. 结论摘要

| # | 结论 | 级别 |
|---|---|---|
| 1 | 设备是 **CV1826**（`/proc/cpuinfo`: `Hardware: Cvitek cv182x`, `Revision: 1826`），armv7 hard-float，**glibc 2.23**，QuickJS **2020-07-05**，逻辑视口 **800×254**（`cfg.json`: 254×800 + `direction 270`） | 真机实测 |
| 2 | 不装 Linux、不用 300 MB 的 buildroot 交叉工具链，用 **zig `-target arm-linux-gnueabihf.2.23`** 就能在 Windows 上编出 X5 能 `dlopen` 的原生模块；产物只要 `GLIBC_2.4` | 真机实测 |
| 3 | 示例通过 `custom_init_jsapis` 注册 `x5demo`，页面使用同名模块的命名导入。没有单独验证库文件名可任意改变。 | 真机实测 |
| 4 | `libs/libjsapi_x5demo.so` 入包，打包器自检三个 JS 的 size/md5；未做篡改包安装测试。 | 真机安装 / 离线校验 |
| 5 | `setViewPort(800)` 和 800×254 根布局可完整显示本示例；其他设计宽度需按宽高比适配。 | 真机实测 |
| 6 | 本次 Zig + libc++ 的 JQ 类模块加载失败，日志含 `undefined symbol`；检查到 STL 符号命名差异。不代表所有 Windows 工具链都不可行。 | 真机实测失败 / 原因推断 |
| 7 | 本轮升级使用递增版本号；同版本重装行为未做对照实验。 | 未验证 |
| 8 | X5P 与 X5 同构（用户口述），本机**未接 X5P**，全部 X5P 结论均未验证 | 未验证 |

## 2. 设备指纹（可复核命令）

```bash
adb shell uname -a
# Linux YoudaoDictionaryPen-080 4.19.164-tag--g23c8a94c91bf … armv7l GNU/Linux

adb shell cat /proc/cpuinfo | grep -E "model name|Features|Hardware|Revision|CPU part"
# model name : ARMv7 Processor rev 4 (v7l)
# Features   : … vfpv3 tls vfpv4 … neon … aes pmull sha1 sha2 crc32
# CPU part   : 0xd03            (Cortex-A53)
# Hardware   : Cvitek cv182x (Flattened Device Tree)
# Revision   : 1826

adb shell ls -l /lib/libc.so.6            # -> libc-2.23.so
adb shell ls -l /lib/libstdc++.so.6       # -> libstdc++.so.6.0.22  (GLIBCXX_3.4.22)
adb shell strings /usr/lib/libquickjs.so | grep "QuickJS memory usage"
# QuickJS memory usage -- 2020-07-05 version, …

adb shell cat /etc/miniapp/resources/cfg.json
# screen: width 254 / height 800 / direction 270 / dbuffer true
# debugger: { "enable": true }
```

| 项 | 值 | 影响 |
|---|---|---|
| SoC | Cvitek cv182x / Revision 1826 | 决定 ARMv7 + NEON |
| libc | glibc 2.23 | 交叉目标必须 `.2.23`，符号需求越界即加载失败 |
| C++ 运行库 | libstdc++ 6.0.22 | 模块内 C++ 必须静态链接运行库 |
| JS 引擎 | QuickJS 2020-07-05 | 头文件必须同版本（`quickjs.h` 结构体布局随版本变） |
| 面板 | 254×800，`direction 270` | 设计尺寸 **800×254**；`fb0/virtual_size` 报 256,1600 是行对齐值，别当视口 |
| 调试 | `debugger.enable: true` | `console.warn`/`error` 会落 `/userdata/applog/YD_PEN_APP.log` |
| 分区 | `/userdata` 124 MB（实测仅剩 39 MB）、`/userdisk` 25 GB | 测试包放 `/tmp`（tmpfs）再 install |

## 3. SDK 是怎么生成的

### 3.1 组成

初版实验目录如下；仓内可复现版本见 [kit](kit/)，不含设备提取库和未跑通的类封装：

```
README.md                     5 分钟上手 + 结论 + 边界
docs/01-device-fingerprint.md 上面的指纹原文
docs/02-native-module.md      加载机制、ABI、L1/L2 差别
docs/03-miniapp-amr.md        包结构、打包、install/start/capture、800×254 适配
docs/04-troubleshooting.md    症状 → 原因 → 处置
docs/05-x5p.md                X5P 同构说明与未验证边界
sdk/include/                  IoT miniapp SDK 头（含 quickjs/quickjs.h）
sdk/src/                      iot_sdk_lib 源码（JQModuleEnv 等）
sdk/lib/libjsapi_proxy.so     真机 /usr/lib 取回的宿主 proxy（符号参考）
examples/native-hello/        最小原生模块（裸 QuickJS C API）
examples/native-class/        类模块源码（本机未通过，保留作反例）
examples/miniapp-hello/       页面 + libs/*.so，可直接打包
scripts/{env,build-module,pack-amr,deploy}.ps1
tools/{pack_amr,elfcheck,dynsyms}.py
dist/                         构建产物
```

### 3.2 构建（Windows，无 Linux）

```powershell
zig c++ -target arm-linux-gnueabihf.2.23 -shared -fPIC -O2 `
    -I sdk\include -o dist\libjsapi_x5demo.so examples\native-hello\x5demo.cpp `
    -Wl,--strip-all
```

实测：`16,764` 字节（未 strip 94,964），`ELF32 / ARM / hard-float`，
`NEEDED: libc.so.6, libdl.so.2`，**只要 `GLIBC_2.4`**。

### 3.3 ABI 闸门

没有 `readelf` 也能验（Windows 上现成 binutils 基本都是 Linux ELF，跑不了）：
自写 `tools/elfcheck.py` 解析 ELF32 头 + `.dynamic` + `.gnu.version_r`，
检查 class / machine / `EF_ARM_ABI_FLOAT_HARD` / GLIBC 需求上限：

```
class   : ELF32 / ARM / flags 0x5000400 (hard-float=True)
needed  : libc.so.6, libdl.so.2
versions: GLIBC_2.4
verdict : PASS
```

同目录 `dynsyms.py` 可以列出“我这个模块要宿主提供什么、又给宿主什么”，
排查 `undefined symbol` 时比 `strings` 靠谱。

### 3.4 打包与装机

`.amr` 是 zip，五个必备文件 `app.js / index.js / page.js / manifest.json / icon.png`，
包内原生模块放 `libs/`。`manifest.json` 的 `cert`（size+md5）必须与真实文件一致，
所以打包脚本重算后自检。

```bash
adb push dist\x5sdk-demo.amr /tmp/x5sdk.amr
adb shell miniapp_cli install /tmp/x5sdk.amr     # {"appid":"…","ret":0}
adb shell miniapp_cli start <appid> index          # 页面名不要带 -- 前缀
adb shell miniapp_cli capture /tmp/x5-run01.png  # 每次换新文件名
adb pull /tmp/x5-run01.png .
```

## 4. 真机验证记录

| 步骤 | 命令/输入 | 结果 |
|---|---|---|
| 装 L1 demo | `miniapp_cli install /tmp/x5sdk2.amr`（appid 自定义，version 1.2.0） | `{"appid":"…","ret":0}` |
| 启动 | `miniapp_cli start <appid> index` | `{"ret":0}` |
| 截图 | `miniapp_cli capture /tmp/s4.png` | 800×254 PNG，21,939 字节 |
| 画面内容 | 页面调用 `hello()` / `add(19,23)` | `hello from x5 native module`、`42`、`module loaded OK` |

判定标准：**返回值正确 + 数值正确 + 页面渲染正常**。本次失败与成功的启动都返回了 `ret:0`。


## 5. 800×254：为什么必须重设视口

把 960×390、`this.setViewPort(960)` 的 3D 塔防装到 X5：顶部 HUD 正常，
**底部生命值条被裁掉**（面板高度只够 800 宽缩放后的 ~325 中前 254）。
另一个示例使用 `setViewPort(800)` + 800×254 样式后内容完整。两者不是同一页面的对照实验。

| 位置 | 960×390 | X5 |
|---|---|---|
| `onLaunch` | `setViewPort(960)` | `setViewPort(800)` |
| `screenInfo` | `{960, 390, 960}` | `{800, 254, 800}` |
| 根节点样式 | `width:960px; height:390px` | `width:800px; height:254px` |
| 相机比例 | 2.46 | 3.15（更宽更扁） |

## 6. 本次 L2 类模块加载失败的分析

照 IoT SDK 写 `JQModuleEnv`/`JQFunctionTemplate` 的类模块，打包上机后日志：

```
ERROR:…/libs/libjsapi_x5class_260203646.so: undefined symbol: _ZN6JQuick10ThreadP…
ReferenceError: could not load module filename 'x5class'
```

把未定义符号列出来，两边 `std::string` 不是一个东西：

```
我们的（zig/libc++）: …ThreadPool7executeE…NSt3__112basic_string…
宿主的（GCC/libstdc++）: …map…NSt7__cxx1112basic_string…
```

**推断**：libc++ 与 libstdc++ 的 STL ABI 差异可能导致符号无法解析；仍需逐项比对宿主导出。
可尝试在 Linux/CI 上用匹配宿主 ABI 的 GCC 交叉工具链重编（本轮未验证），
参考本仓 `chezixiang/x3s` 与 `chezixiang/s7p` 里同一条“Zig 目标 + QuickJS 头”的路线；
本机 `G:\toolchains\…2018.11-1\bin` 里的 gcc/g++ 是 **0 字节**（Linux 工具链在 Windows
解压后符号链接丢失），`readelf` 也是 Linux ELF，这也是走 zig 的直接原因。

**可用的替代**：模块内部随便用 C++（`std::string`/`std::vector`），
只要**不跨越模块边界**（不导出/不引用宿主的 STL 签名函数），L1 风格就够用。

## 7. 踩坑（按现象检索）

| 现象 | 原因 | 处置 |
|---|---|---|
| `SyntaxError: Could not find export 'default' in module 'x5demo'` | 页面 `import mod from 'x5demo'`，模块没导出 `default` | 用命名导入 `import { hello } from 'x5demo'`，或模块补 `default` 导出 |
| 装完没变化 | 可能仍是旧版本 | 对照安装目录中 manifest 和文件内容，再升版本复测 |
| 截图恒 ~1436 字节 | 空帧（应用没起来/import 崩） | 先看 `YD_PEN_APP.log`，别猜屏幕 |
| 直接跑 `/usr/bin/miniapp` 报 `libyddal_base_log.so` 找不到 | 宿主只能由守护拉起 | 一律走 `miniapp_cli` |
| `adb shell 'ps \| grep "a\|b"'` 报错/命令被拆 | 双层引号被本地 shell 吃掉 | 本地过滤，或把脚本 push 上去跑 |
| PowerShell 脚本中文报 `missing the terminator` | PS 5.1 按 ANSI 读无 BOM UTF-8 | 脚本存 UTF-8 **with BOM** |
| 灭屏截图拿到旧帧 | `screen_on=0` | `send_event power press/release` 唤醒后换新路径重截 |

## 8. 验证级别与边界

| 项 | 级别 |
|---|---|
| 设备指纹（CV1826 / armv7 / glibc 2.23 / 800×254 / QuickJS 2020-07-05） | 真机实测 |
| L1 原生模块（编 → 装 → 加载 → 返回值 → 截图） | 真机实测 |
| `.amr` 手工打包 + cert 校验 + install/start/capture 闭环 | 真机实测 |
| `setViewPort(800)` 与 800×254 布局 | 真机实测 |
| L2 类模块 | 上机加载失败，未验证替代工具链 |
| X5P | **未验证**（无设备，同构结论来自用户口述） |
| 触摸坐标标定（`tp_direction 270 / tp_xoffset 113`） | 未验证 |
| 零售 SKU / 固件营销版本号 | 未采集（只有内核 tag 与 Buildroot 2021.05-rc3） |

## 9. 与仓内其它笔记的关系

- 通用 Falcon/小程序知识：`chezixiang/rk3562-app`、`wanfeng74/全平台`
- 机型取证方法论（先探测后结论）：`chezixiang/device-capability-probing.md`
- 跨机型差异（cvis / cvi 标签、屏幕尺寸矩阵）：`wanfeng74/全平台/源笔记/B-设备与系统.md`
  与 `D-原生与移植.md`；**注意 `cvi` 是他仓 SDK 的构建目标名，不等于本文件的 `cvis` 标签**
- 一页版命令：[速查卡](速查卡.md)
