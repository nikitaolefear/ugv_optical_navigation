param([ValidateSet('Start','Verify','Stop','Status')][string]$Action='Start')
$ErrorActionPreference='Stop'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$run=Join-Path $PSScriptRoot 'BETA1-SIMULATOR\runtime\integrated'
$scriptPath=Join-Path $PSScriptRoot 'demo_stack.py'
New-Item -ItemType Directory -Force -Path $run | Out-Null
$ready=Join-Path $run 'ready'
$stopFile=Join-Path $run 'stop'
$closed=Join-Path $run 'closed'
$mutex=New-Object Threading.Mutex($false,'Local\UGVBeta1Demo')
if (!$mutex.WaitOne(0)) {throw 'Інша операція DEMO ще триває'}
try {
    $worker=$null
    if (Test-Path $ready) {
        $worker=Get-Process -Id ([int](Get-Content $ready -Raw)) -ErrorAction SilentlyContinue
        if ($worker -and $worker.ProcessName -ne 'python') {throw 'PID належить іншій програмі'}
    }
    if ($Action -eq 'Start') {
        if ($worker) {throw 'DEMO вже працює'}
        if (!(Test-Path $python)) {throw 'Створіть .venv згідно з DEMO.md'}
        $busy=[Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() |
            Where-Object Port -in 5051,5062,8765
        if ($busy) {throw 'Порт DEMO зайнятий. Спершу зупиніть попередній стек.'}
        foreach ($file in @($ready,$stopFile,$closed)) {
            if (Test-Path $file) {Remove-Item -LiteralPath $file}
        }
        $proc=Start-Process -FilePath $python -ArgumentList 'demo_stack.py serve' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardError "$run\stack.log" -RedirectStandardOutput "$run\result.log"
        for ($i=0; $i -lt 100; $i++) {
            if (Test-Path $ready) {break}
            if ($proc.HasExited) {throw "Помилка запуску. Див. $run\stack.log"}
            Start-Sleep -Milliseconds 200
        }
        if (!(Test-Path $ready)) {New-Item -ItemType File -Force $stopFile | Out-Null; throw 'Таймаут запуску'}
        Write-Output 'DEMO http://127.0.0.1:8765/   Owner http://127.0.0.1:5062/'
    } elseif (!$worker) {
        if ($Action -eq 'Verify') {throw 'Спершу запустіть DEMO'}
        Write-Output 'DEMO OFF'
    } elseif ($Action -eq 'Stop') {
        New-Item -ItemType File -Force $stopFile | Out-Null
        if (!$worker.WaitForExit(30000) -or !(Test-Path $closed)) {throw "Зупинку не підтверджено. Див. $run\stack.log"}
        Get-Content "$run\result.log" -Tail 1
        Write-Output 'DEMO OFF'
    } elseif ($Action -eq 'Verify') {
        & $python $scriptPath verify
        if ($LASTEXITCODE) {throw 'Перевірка DEMO не пройдена'}
    } else {
        Invoke-RestMethod http://127.0.0.1:8765/api/beta1/state |
            Select-Object transport,phase,armed,confirmed_brake,traction_allowed,fresh
    }
} finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
