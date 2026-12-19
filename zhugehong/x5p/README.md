# X5P：与 X5 同构（含未验证边界）

在本目录运行 `powershell -NoProfile -File .\build.ps1` 即可调用[共享 SDK](../x5/kit/README.md)。请同时检出相邻的 `x5/kit`，产物位于 `../x5/kit/dist/`。此入口构建已通过，真机验证仅覆盖 X5。

## 1. 结论

用户现场确认：「**X5P 和 X5 一样**」。
即 X5P 与 X5 共用同一套机型差异与同一份构建产物：

- SoC 家族：Cvitek CV1826（`cv182x`，`Revision: 1826`）
- 架构/libc：armv7 hard-float + glibc 2.23
- JS 引擎：QuickJS 2020-07-05
- 逻辑视口：800×254（254×800 面板 + `direction: 270`）

因此 **X5 的 SDK 产物不区分 X5 / X5P**：同一份 `libjsapi_*.so`、同一个 `.amr`
预期两台通吃，不需要第二套工具链或第二份 `setViewPort`。

具体构建与验证方法全部见 [../x5/README.md](../x5/README.md) 与
[../x5/速查卡.md](../x5/速查卡.md)。

## 2. 未验证边界（必须原样保留）

| 项 | 级别 |
|---|---|
| X5 真机（CV1826）全部结论 | 真机实测 |
| X5P 真机 | **未接入、未验证** |
| “X5P 与 X5 同构” | **用户口述**，非本机取证 |
| X5P 的 SKU / 固件号 / 指纹输出 | 未采集 |

按本仓口径（只写有证据的结论），第 2 行以下都不能当已验证事实。换到 X5P 上
第一件事仍是跑一遍指纹：

```bash
adb shell uname -a
adb shell grep -E "Hardware|Revision" /proc/cpuinfo
adb shell ls -l /lib/libc.so.6
adb shell cat /etc/miniapp/resources/cfg.json
adb shell strings /usr/lib/libquickjs.so | grep "QuickJS memory usage"
```

四行输出全部与 X5 一致，才可以沿用 `-target arm-linux-gnueabihf.2.23` 与 800×254；
任何一项不同，ABI 与设计尺寸都要重算（跨机型照抄命令是这类笔记里最常见的翻车点）。

## 3. 机型坐标

| 机型 | SoC | 架构 / libc | 逻辑屏 | 来源 |
|---|---|---|---|---|
| X5 | Cvitek cv182x（Rev 1826） | armv7 HF / glibc 2.23 | 800×254 | 本机真机实测 |
| X5P | 同 X5（口述） | 同 X5（未验证） | 同 X5（未验证） | 用户口述 |
| S6 / S7 / X5 Pro 家族 | CV1826 家族 | armv7 | 640×260 / 1020×240 / 800×254 | 他仓记录，未在本机复现 |

他仓记录见 `wanfeng74/全平台/源笔记/B-设备与系统.md`；同家族不同 SKU 的屏幕与
libc 仍可能不同，不能拿 S7 的结论替代 X5P 的取证。
