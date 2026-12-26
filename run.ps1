Set-Location $PSScriptRoot
& (Join-Path $env:USERPROFILE '.venvs\safe-arm\Scripts\python.exe') -m safe_arm.app @args
