# X5 / X5P · Falcon 原生开发包

从源码构建 QuickJS 模块和可安装的 Falcon 示例。依赖 Windows PowerShell、Python 3.9+ 和 Zig（实测 0.13.0），部署另需 adb。把 zig 和 python 放入 PATH，或把 `X5_ZIG`、`X5_PYTHON` 设为可执行文件路径。工具链本体不入库。

在本目录运行：

```powershell
powershell -NoProfile -File .\build.ps1
python tools\dynsyms.py dist\libjsapi_x5demo.so --defined --grep custom_init_jsapis
```

构建脚本编译 `examples/native-hello/x5demo.cpp`，执行 ELF 检查，将新库复制到示例页面的 `libs/`，再生成 `dist/x5sdk-demo.amr` 并核对 JS 文件的大小和 MD5。无需事先安装设备库。保留了 QuickJS 头文件原始许可；宿主注册函数仅有 C 接口声明，不分发原厂固件库或 JQ 类封装。

## 安装到测试笔

确认仅连接目标设备，且示例 ID `8002026121900007` 未被其他应用占用。以下命令会安装或更新该 ID，切到前台并截图。自建项目请替换 ID、名称及版本，保持打包参数与页面元数据一致。

```powershell
powershell -NoProfile -File scripts\env.ps1
powershell -NoProfile -File scripts\deploy.ps1 -Amr dist\x5sdk-demo.amr -AppId 8002026121900007 -Shot dist\shot.png
```

示例 1.4.0 在 X5 上显示 `hello from x5 native module` 和 `42`。X5P 的入口调用同一构建脚本，尚无第二台设备的运行记录。ABI 检查不能证明宿主能解析所有符号；遇到空白页先核对导入名和宿主日志。

![X5 原生调用实测](x5-native-level1.png)

## 改成自己的模块

修改 `examples/native-hello/x5demo.cpp` 的注册名、导出列表和函数，同时更新 `examples/miniapp-hello/index.js` 的命名导入。若改库名，更新构建脚本内名称及路径，并确认示例 `libs/` 只有要发布的库。打包工具只覆盖本例三份 JS、图标及一级 `libs/*.so`，不会自动收集其他资源或编译 Vue 单文件组件。
