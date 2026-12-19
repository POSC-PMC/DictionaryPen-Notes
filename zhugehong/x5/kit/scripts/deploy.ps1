<#
.SYNOPSIS
  装机三步 + 取证：push → miniapp_cli install → start → capture → pull。

.DESCRIPTION
  遵守真机约束：
    * .amr 用绝对路径安装（/tmp/xxx.amr）
    * 退出码不可靠，只解析 JSON 里的 ret
    * start 的页面参数不带 -- 前缀
    * 截图必须换新路径，否则可能拿到旧帧；返回 ~1436 字节基本=空帧

.EXAMPLE
  powershell -File scripts\deploy.ps1 -Amr dist\demo.amr -AppId 8002026121900007 -Shot dist\shot.png
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Amr,
    [Parameter(Mandatory = $true)][string]$AppId,
    [string]$Page = "index",
    [string]$Shot = "",
    [string]$Serial = "",
    [string]$Remote = "/tmp/x5sdk-deploy.amr",
    [int]$WaitSeconds = 4,
    [switch]$NoStart
)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)

$amrPath = if (Test-Path $Amr) { (Resolve-Path $Amr).Path } else { Join-Path $root $Amr }
if (-not (Test-Path $amrPath)) { throw ".amr 不存在: $Amr" }
if (-not $Shot) {
    New-Item -ItemType Directory -Force (Join-Path $root "dist") | Out-Null
    $Shot = Join-Path $root "dist\shot-$((Get-Date).ToString('HHmmss')).png"
}

$script:AdbExe = (Get-Command adb -ErrorAction SilentlyContinue).Source
if (-not $script:AdbExe) { throw "adb 不在 PATH" }
$adbBase = @()
if ($Serial) { $adbBase = @("-s", $Serial) }

function Invoke-AdbTool([string[]]$argv) {
    # adb 把进度/提示写 stderr；在 PS 5.1 下 2>&1 + Stop 会把正常输出变成
    # terminating error，所以这里固定用 Continue 并把两条流都当文本收。
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & $script:AdbExe @adbBase @argv 2>&1 | ForEach-Object { "$_" }
        return (($out -join "`n").Trim())
    } finally {
        $ErrorActionPreference = $prev
    }
}

Write-Host "[1/5] push  $amrPath -> $Remote"
$r = Invoke-AdbTool @("push", $amrPath, $Remote); Write-Host "      $r"

Write-Host "[2/5] install"
$r = Invoke-AdbTool @("shell", "miniapp_cli install $Remote")
Write-Host "      $r"
if ($r -notmatch '"ret"\s*:\s*0') { throw "install 未返回 ret:0（看上面的原文）" }

if (-not $NoStart) {
    Write-Host "[3/5] start $AppId $Page"
    $r = Invoke-AdbTool @("shell", "miniapp_cli start $AppId $Page")
    Write-Host "      $r"
    Start-Sleep -Seconds $WaitSeconds
}

$shotName = "/tmp/x5sdk-shot-$((Get-Date).ToString('HHmmss')).png"
Write-Host "[4/5] capture -> $shotName"
$r = Invoke-AdbTool @("shell", "miniapp_cli capture $shotName")
Write-Host "      $r"

Write-Host "[5/5] pull"
$null = Invoke-AdbTool @("pull", $shotName, $Shot)
if (Test-Path $Shot) {
    $len = (Get-Item $Shot).Length
    Write-Host ("      {0} ({1:N0} bytes)" -f $Shot, $len)
    if ($len -lt 5000) {
        Write-Warning "截图 <5000 字节，通常是空帧：应用没起来/页面崩了。先看 /userdata/applog/YD_PEN_APP.log"
    }
} else {
    Write-Warning "没拉到截图"
}
