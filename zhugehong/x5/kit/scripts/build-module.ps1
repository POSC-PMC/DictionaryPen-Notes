<#
.SYNOPSIS
  为 X5 (armv7 / glibc 2.23) 交叉编译一个 QuickJS 原生模块 .so。

.EXAMPLE
  powershell -File scripts\build-module.ps1 -Source examples\native-hello\x5demo.cpp -Name x5demo

.EXAMPLE
  # 同时编多个源文件，并把结果放到 dist/（默认）
  powershell -File scripts\build-module.ps1 -Source a.cpp,b.cpp -Name mymod -Out dist\libjsapi_mymod.so
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string[]]$Source,
    [Parameter(Mandatory = $true)][string]$Name,       # 模块名，同时决定默认输出名
    [string]$Out = "",
    [string]$Zig = "",
    [string]$Target = "arm-linux-gnueabihf.2.23",     # 设备 glibc 2.23
    [int]$Opt = 2,
    [switch]$KeepSymbols
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$include = Join-Path $root "sdk\include"

if (-not $Out) {
    New-Item -ItemType Directory -Force (Join-Path $root "dist") | Out-Null
    $Out = Join-Path $root "dist\libjsapi_$Name.so"
}

if (-not $Zig) {
    $Zig = $env:X5_ZIG
    if (-not $Zig) {
        foreach ($c in @("zig")) {
            $cmd = Get-Command $c -ErrorAction SilentlyContinue
            if ($cmd) { $Zig = $cmd.Source; break }
        }
    }
}
if (-not $Zig -or -not (Test-Path $Zig)) {
    throw "找不到 zig.exe；设置 X5_ZIG 或用 -Zig 指定"
}

$files = @()
foreach ($s in $Source) {
    $p = if (Test-Path $s) { (Resolve-Path $s).Path } else { Join-Path $root $s }
    if (-not (Test-Path $p)) { throw "源文件不存在: $s" }
    $files += $p
}

$args = @(
    "c++",
    "-target", $Target,
    "-shared", "-fPIC", "-O$Opt",
    "-Wno-c99-designator",                 # iot_sdk_lib 里的 C99 指示符混用
    "-I", $include,
    "-o", $Out
) + $files

Write-Host "zig        : $Zig"
Write-Host "target     : $Target"
Write-Host "include    : $include"
Write-Host "sources    : $($files -join ', ')"
Write-Host "output     : $Out"
Write-Host "----------------------------------------"

if (-not $KeepSymbols) { $args += @("-Wl,--strip-all") }

& $Zig @args
if ($LASTEXITCODE -ne 0) { throw "编译失败 (exit $LASTEXITCODE)" }

Write-Host ""
Write-Host ("OK  {0}  ({1:N0} bytes)" -f $Out, (Get-Item $Out).Length)
Write-Host "下一步：python tools\elfcheck.py `"$Out`""
