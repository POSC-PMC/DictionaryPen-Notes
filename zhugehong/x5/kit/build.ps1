$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = if ($env:X5_PYTHON) { $env:X5_PYTHON } else { 'python' }
    & .\scripts\build-module.ps1 -Source examples\native-hello\x5demo.cpp -Name x5demo
    & $python tools\elfcheck.py dist\libjsapi_x5demo.so
    if ($LASTEXITCODE) { throw 'ABI check failed' }
    New-Item -ItemType Directory -Force examples\miniapp-hello\libs | Out-Null
    Copy-Item dist\libjsapi_x5demo.so examples\miniapp-hello\libs\ -Force
    & .\scripts\pack-amr.ps1 -Src examples\miniapp-hello -Out dist\x5sdk-demo.amr -Name 'X5 SDK Native Demo' -AppId 8002026121900007 -Version 1.4.0 -Python $python
} finally { Pop-Location }
