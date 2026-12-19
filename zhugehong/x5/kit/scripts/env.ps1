<#
.SYNOPSIS
  检查本机 SDK 依赖：zig、Python、adb、以及（可选）连接的 X5 设备。

.DESCRIPTION
  全部只读，不写设备。缺什么会明确告诉你装什么。
#>
[CmdletBinding()]
param(
    [string]$Device = ""
)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)

function Report($name, $ok, $detail) {
    $flag = if ($ok) { "OK  " } else { "MISS" }
    Write-Host ("[{0}] {1,-10} {2}" -f $flag, $name, $detail)
}

# --- zig：SDK 的唯一交叉编译器（不需要 Linux 工具链） ---
$zig = $env:X5_ZIG
if (-not $zig) {
    foreach ($c in @("zig")) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd) { $zig = $cmd.Source; break }
    }
}
if ($zig -and (Test-Path $zig)) {
    $v = (& $zig version 2>&1) -join " "
    Report "zig" $true "$zig  ($v)"
} else {
    Report "zig" $false "未找到；下载 https://ziglang.org/download/ 解压后把 zig.exe 放进 PATH 或设 X5_ZIG"
}

# --- python：tools/pack_amr.py、tools/elfcheck.py ---
$py = $env:X5_PYTHON
if (-not $py) {
    foreach ($c in @("python", "python3")) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd) { $py = $cmd.Source; break }
    }
}
if ($py -and (Test-Path $py)) {
    $v = (& $py -V 2>&1) -join " "
    Report "python" $true "$py  ($v)"
} else {
    Report "python" $false "未找到；需要 3.9+ 跑 tools/*.py"
}

# --- adb ---
$adb = (Get-Command adb -ErrorAction SilentlyContinue).Source
if ($adb) {
    Report "adb" $true $adb
} else {
    Report "adb" $false "未找到；https://developer.android.com/studio/releases/platform-tools"
}

# --- 设备 ---
if ($adb) {
    $lines = & adb devices 2>&1 | Select-Object -Skip 1 | Where-Object { $_ -match "\S+\s+(device|unauthorized|offline)" }
    if ($Device) { $lines = $lines | Where-Object { ($_ -split "\s+")[0] -eq $Device } }
    if (-not $lines) {
        Report "device" $false "没有连接的笔；检查 USB/开发者模式"
    } else {
        $serial = ($lines | Select-Object -First 1) -split "\s+" | Select-Object -First 1
        Report "device" $true "connected"
        $kernel = (& adb -s $serial shell uname -rm 2>&1) -join " "
        $libc = (& adb -s $serial shell ls -l /lib/libc.so.6 2>&1) -join " "
        $cfg = (& adb -s $serial shell cat /etc/miniapp/resources/cfg.json 2>&1) -join " "
        $wh = if ($cfg -match '"width"\s*:\s*(\d+)') { $matches[1] } else { "?" }
        $hh = if ($cfg -match '"height"\s*:\s*(\d+)') { $matches[1] } else { "?" }
        $dir = if ($cfg -match '"direction"\s*:\s*(\d+)') { $matches[1] } else { "?" }
        Write-Host "     kernel : $kernel"
        Write-Host "     libc   : $libc"
        Write-Host "     panel  : ${wh}x${hh} (direction $dir)"
        $quickjs = (& adb -s $serial shell strings /usr/lib/libquickjs.so 2>&1 |
                    Select-String -Pattern "QuickJS memory usage -- (\S+) version" |
                    Select-Object -First 1)
        if ($quickjs) { Write-Host "     quickjs: $($quickjs.Line.Trim())" }
    }
}

Write-Host ""
Write-Host "SDK root: $root"
Write-Host "提示：zig 是必需项；此示例使用 QuickJS C 接口，不使用宿主 C++ 封装。"
