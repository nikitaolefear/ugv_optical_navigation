# One command DEMO launch for Windows. Does not install on Raspberry Pi.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = "C:\Users\user\UGV-Day30\beta1-hmi-backend\.venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }
Set-Location $Root
& $Python "$Root\run_beta1_demo.py"
