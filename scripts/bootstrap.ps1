$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location (Split-Path -Parent $root)
& (Join-Path $root "tasks.ps1") db:init
