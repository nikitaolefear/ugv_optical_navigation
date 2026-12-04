# Offline Edge/Chrome screenshots for DAY 32 HMI failure mocks. No Pi POSTs.
$ErrorActionPreference = 'Stop'
$pkg = (Resolve-Path $PSScriptRoot).Path
$secure = 'C:\Users\user\Documents\UGV-Day32-secure-20261202\hmi-failure\screenshots'
New-Item -ItemType Directory -Force -Path $secure | Out-Null

$edgeCandidates = @(
  'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
  'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
  'C:\Program Files\Google\Chrome\Application\chrome.exe'
)
$browser = $edgeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $browser) { throw 'No Edge/Chrome found for headless screenshots' }

$port = 8765
$serve = Start-Process -PassThru -WindowStyle Hidden -FilePath python -ArgumentList @(
  '-m', 'http.server', "$port", '--directory', $pkg
)
Start-Sleep -Seconds 1

$scenarios = @(
  'ready', 'pixhawk_down', 'reboot', 'manual_mode', 'owner_down',
  'heartbeat_stale', 'stop_latched', 'wifi_lost', 'nginx_down'
)
$viewports = @(
  @{ Name = 'sigma-1280x800'; W = 1280; H = 800 },
  @{ Name = 'portrait-800x1280'; W = 800; H = 1280 },
  @{ Name = 'desktop-1920x1200'; W = 1920; H = 1200 }
)

try {
  foreach ($vp in $viewports) {
    foreach ($sc in $scenarios) {
      $out = Join-Path $secure ("{0}__{1}.png" -f $vp.Name, $sc)
      $url = "http://127.0.0.1:$port/mock/tablet-failure.html?scenario=$sc"
      $args = @(
        '--headless=new',
        '--disable-gpu',
        '--hide-scrollbars',
        '--force-device-scale-factor=1',
        ("--window-size={0},{1}" -f $vp.W, $vp.H),
        ("--screenshot={0}" -f $out),
        $url
      )
      $p = Start-Process -FilePath $browser -ArgumentList $args -PassThru -Wait -WindowStyle Hidden
      Start-Sleep -Milliseconds 300
      if (-not (Test-Path $out)) { throw "Screenshot missing: $out (exit $($p.ExitCode))" }
      Write-Output $out
    }
  }
}
finally {
  if ($serve -and -not $serve.HasExited) {
    Stop-Process -Id $serve.Id -Force
  }
}
