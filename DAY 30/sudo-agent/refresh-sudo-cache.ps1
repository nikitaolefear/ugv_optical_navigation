# Open ControlMaster + refresh sudo timestamp (interactive password once per window).
# Does not store the password.
param(
  [string]$HostAlias = "raspberrypi"
)
$check = & ssh -O check $HostAlias 2>&1
if ($LASTEXITCODE -ne 0) {
  Write-Host "Starting ControlMaster to $HostAlias ..."
  ssh -fN $HostAlias
}
Write-Host "Refreshing sudo timestamp (password prompt if cache expired) ..."
ssh -t $HostAlias "sudo -v && echo SUDO_CACHE_OK && sudo -n true && echo SUDO_N_OK"
