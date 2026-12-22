$ErrorActionPreference = 'Stop'
$frontend = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendRoot = 'C:\Users\user\UGV-Day30\beta1-hmi-backend'
$tokenDir = Join-Path $env:LOCALAPPDATA 'UGV-Beta1-Frontend'
$tokenFile = Join-Path $tokenDir 'operator.token'

function Test-Port([int]$Port) {
  $hit = netstat -ano | Select-String -Pattern (":$Port\s+") | Select-String 'LISTENING'
  return [bool]$hit
}

if (-not (Test-Port 5051)) {
  $python = Join-Path $backendRoot '.venv\Scripts\python.exe'
  if (-not (Test-Path $python)) { throw "Backend venv not found: $python" }
  $op = [guid]::NewGuid().ToString('N')
  $en = [guid]::NewGuid().ToString('N')
  $si = [guid]::NewGuid().ToString('N')
  New-Item -ItemType Directory -Force -Path $tokenDir | Out-Null
  Set-Content -Path $tokenFile -Value $op -Encoding ascii
  $backendCmd = @"
`$env:BETA_OPERATOR = '$op'
`$env:BETA_ENGINEER = '$en'
`$env:BETA_SIMULATOR = '$si'
Set-Location '$backendRoot\deploy_snapshot_20261116\hmi\web_hmi'
& '$python' -m beta1 beta1\demo.json
"@
  Start-Process -FilePath powershell -ArgumentList @('-NoProfile', '-Command', $backendCmd) -WindowStyle Hidden
  $deadline = (Get-Date).AddSeconds(15)
  while (-not (Test-Port 5051)) {
    if ((Get-Date) -gt $deadline) { throw 'Backend did not start on 127.0.0.1:5051' }
    Start-Sleep -Milliseconds 300
  }
} elseif (-not (Test-Path $tokenFile) -and -not $env:BETA_OPERATOR) {
  Write-Host 'Backend already listens on 5051. Set BETA_OPERATOR to the operator token of that process.'
}

$env:BETA_OPERATOR = if ($env:BETA_OPERATOR) { $env:BETA_OPERATOR } elseif (Test-Path $tokenFile) { (Get-Content $tokenFile -Raw).Trim() } else { '' }
Set-Location $frontend
python (Join-Path $frontend 'serve.py') --host 127.0.0.1 --port 8765
