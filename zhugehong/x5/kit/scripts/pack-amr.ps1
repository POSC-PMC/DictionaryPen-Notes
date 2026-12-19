<#
.SYNOPSIS
  把页面目录（app.js/index.js/page.js/icon.png[/libs/*.so]）打成 Falcon .amr。

.DESCRIPTION
  调用 tools/pack_amr.py：重建 manifest.json 的 cert（size+md5），把 libs/*.so
  原样入包，最后自检条目与 cert 一致性。改完代码一定要升 -Version，
  同版本号重装不会覆盖旧文件（实测）。

.EXAMPLE
  powershell -File scripts\pack-amr.ps1 -Src examples\miniapp-hello -Out dist\demo.amr `
      -Name "X5 SDK Native Demo" -AppId 8002026121900007 -Version 1.0.0
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Src,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Name = "",
    [string]$AppId = "",
    [string]$Version = "",
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)

$srcPath = if (Test-Path $Src) { (Resolve-Path $Src).Path } else { Join-Path $root $Src }
if (-not (Test-Path $srcPath)) { throw "源码目录不存在: $Src" }

if (-not $Python) {
    $Python = $env:X5_PYTHON
    if (-not $Python) {
        foreach ($c in @("python", "python3")) {
            $cmd = Get-Command $c -ErrorAction SilentlyContinue
            if ($cmd) { $Python = $cmd.Source; break }
        }
    }
}
if (-not $Python) { throw "找不到 python；设置 X5_PYTHON 或 -Python" }

$outPath = if ([IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path $root $Out }
$packer = Join-Path $root "tools\pack_amr.py"

$args = @($packer, $srcPath, $outPath)
if ($Name)    { $args += @("--name", $Name) }
if ($AppId)   { $args += @("--appid", $AppId) }
if ($Version) { $args += @("--version", $Version) }

& $Python @args
if ($LASTEXITCODE -ne 0) { throw "打包或 cert 校验失败" }
