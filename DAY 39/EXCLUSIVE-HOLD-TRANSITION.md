# DAY 39 — EXCLUSIVE HOLD TRANSITION PREPARATION

**READY FOR OPERATOR EXECUTION — YES after separate operator admission and live preflight. LIVE HOLD TRANSITION — NOT RUN.** This prepares one MANUAL → HOLD request in the existing exclusive service window. It does not run the stability recorder or change any Pixhawk settings.

## Provenance and compatibility

- The historical DAY32 procedure in [HOLD-STABILITY-PREFLIGHT](../DAY%2032/HOLD-STABILITY-PREFLIGHT.md) separates Owner-down, the one mode change and the later 35-minute acceptance. The [Post-POWER1 runbook](../DAY%2036/POST-POWER1-EXECUTION-RUNBOOK.md) records the 2026-12-04 use of one `stop_latch_test.hold_bench.hold_sender` SET_MODE request, custom_mode 4. The local source copy [hold_bench.py](../deploy_snapshot_20261116/hold/hold_bench.py) is tracked at `69e4eec71db3a28427c5c1b738226d2e14569c47`, blob `79fe8754f8008113f7a3c02bfc23d737cdf0b876`, SHA-256 `7252b6691663878adc12cfdce4e67c057f3c09f6cb94ae83aa5f4b78c4c80cf3`. It packs a single SET_MODE to the target system, CUSTOM_MODE_ENABLED, mode 4, source 255/190. The new tool uses that frame and the DAY39 exclusive descriptor path. SET_MODE has a target system field; HEARTBEAT verification checks system/component 1/1.
- Local startup review of the [fixed HOLD-only launcher](../DAY%2031/hold-only-recovery/start_hold_only.py) and [pinned Stage B Owner baseline](../DAY%2037/stage-d64/bundle/original/owner/owner/stop_latch_test/hold_runner.py) found no startup MANUAL command. The launcher selects observe-only, brake HOLD-only and a boot ID, without bench HOLD or CH6 mode-change options. The Owner constructs a sender, but the maintenance callback requires an enabled bench path; CH6 and other control paths are separately gated. `INITIAL_MODE` is an FC boot setting. Local review supports preserving HOLD when Owner restarts without FC reboot. Live startup and post-restore mode are still to be verified for this exact Pi.
- Reused exclusive readback compatibility base `2031f346a7df1b26d75a3e3dbe48c5a824d859aa`. The shared readback module exposes its existing serial scope and session lock, and lets the checker accept explicitly supplied modes. Its standalone readback continues to require MANUAL.

## Checks and recovery

Before Owner-down the tool requires the boot-local observe-only/HOLD-only profile, stable active Owner and sole serial owner, expected socket identity and pinned helper, fresh MANUAL/DISARMED, trusted inhibit, STOP, no movement, PWM 999/999 and RELEASE blocking, ExternalNav TX off/sent 0, and a kernel cursor. After Owner-down it checks the same serial device identity, exclusive descriptor and no Owner PID, trusted inhibit and continuous journal coverage, then fresh MANUAL/DISARMED HEARTBEAT from ArduPilot Rover 1/1. Operator must maintain physical isolation, brakes APPLY and STOP throughout the window, including while the Owner API is offline.

The tool writes a private attempt marker before its single serial write. A timeout or ambiguous partial write never triggers a second request, and the same staging directory cannot run transition again. Confirmation requires a fresh 1/1 DISARMED HOLD HEARTBEAT within five seconds. Success requires the unchanged restored Owner profile, sole ownership and 60 seconds of continuous HOLD/DISARMED with all original protections. Restore after an unconfirmed request accepts either MANUAL or HOLD for observation, but does not mark transition PASS. FC reboot, USB events, inhibit loss, ARMED, unexpected mode or a failed restore remain failures. Restore uses the approved stale-socket helper after Owner and serial gates.

Windows mock tests passed for valid pre/post modes, ARMED, wrong component, wrong vehicle type, unexpected mode, timeout on MANUAL after send, exact SET_MODE frame, one write despite a partial write and repeat marker, and recovery after success/timeout/serial error. Tests verified that a confirmed transition requests a HOLD-only 60-second observation. No live hardware, Linux service or serial operation was exercised in this task.

## SHA-256 and files

| Staged file | SHA-256 |
| --- | --- |
| `exclusive_hold_transition.py` | `ad78f18bd37cf7a083a66d3a709c09069b014146b5f9ba2e49097596b4dc029c` |
| `exclusive_readback.py` | `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888` |
| `hold_observer.py` | `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12` |
| `clear-backend-sock` | `eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03` |
| `record_hold_stability.py` | `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be` |

New transition module, shared helper refactor, scoped LF rule, and documentation are the only changes. Installed Owner files remain untouched.

## Exact operator commands

Before starting, confirm fresh approved brake parameter readback, separate Owner-down admission for one MANUAL → HOLD transition, physical traction isolation, both brakes APPLY, platform fixed and STOP available. Do not run concurrent Owner start/stop or another serial process. Enter sudo password directly in the operator SSH terminal.

From Windows PowerShell in this worktree:

```powershell
$key = Join-Path $env:USERPROFILE '.ssh\id_ed25519'
$pi = 'ugvs2@192.168.110.60'
$sshArgs = @('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-i',$key)
$files = @('DAY 39/readback/exclusive_hold_transition.py',
           'DAY 39/readback/exclusive_readback.py',
           'DAY 39/readback/hold_observer.py',
           'DAY 39/readback/clear-backend-sock',
           'DAY 31/integration/record_hold_stability.py')
Get-FileHash -Algorithm SHA256 -LiteralPath $files
$inbox = (ssh @sshArgs $pi 'mktemp -d /home/ugvs2/ugv-hold-transition.XXXXXXXX').Trim()
if ($LASTEXITCODE -ne 0 -or $inbox -notmatch '^/home/ugvs2/ugv-hold-transition\.[A-Za-z0-9]+$') { throw 'Inbox creation failed' }
scp @sshArgs @files "${pi}:${inbox}/"
if ($LASTEXITCODE -ne 0) { throw 'Upload failed' }
$inbox
ssh -t @sshArgs $pi
```

In the Pi SSH terminal:

```bash
read -r -p 'Windows inbox path: ' inbox
[[ "$inbox" =~ ^/home/ugvs2/ugv-hold-transition\.[A-Za-z0-9]+$ ]] || exit 1
sudo -v || exit 1
sudo test -x /usr/local/libexec/ugv-pixhawk-owners || exit 1
py=/opt/ugv-disarm/venv-owner/bin/python
sudo "$py" -EsB -c 'from pymavlink.dialects.v20 import ardupilotmega' || exit 1
work=$(sudo mktemp -d /var/tmp/ugv-hold-root.XXXXXXXX) || exit 1
for file in exclusive_hold_transition.py exclusive_readback.py hold_observer.py clear-backend-sock record_hold_stability.py; do
  sudo install -m 0600 -- "$inbox/$file" "$work/$file" || exit 1
done
sudo sha256sum -c <<EOF || exit 1
ad78f18bd37cf7a083a66d3a709c09069b014146b5f9ba2e49097596b4dc029c  $work/exclusive_hold_transition.py
ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888  $work/exclusive_readback.py
ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12  $work/hold_observer.py
eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03  $work/clear-backend-sock
38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be  $work/record_hold_stability.py
EOF
printf 'Root staging path for recovery: %s\n' "$work"
job=ugv-day39-exclusive-hold-transition
sudo systemd-run --wait --unit="$job" --property=RuntimeMaxSec=240   --property=TimeoutStopSec=100 "$py" -EsB "$work/exclusive_hold_transition.py"   transition --owner-down-admitted
sudo journalctl -u "$job.service" -b --no-pager
```

Success requires `HOLD_HEARTBEAT_CONFIRMED`, `POST_RESTORE_60S_PASS` and `HOLD_TRANSITION_PASS`. After interrupted execution, first verify physical protections. The transient unit can continue cleanup when SSH disconnects. For forced termination or incomplete restore, confirm the transient job has finished, set `work` to the same printed root staging directory and run:

```bash
sudo systemctl show ugv-day39-exclusive-hold-transition.service -p ActiveState -p MainPID
sudo systemctl show ugv-hmi.service -p ActiveState -p MainPID -p NRestarts
py=/opt/ugv-disarm/venv-owner/bin/python
sudo "$py" -EsB "$work/exclusive_hold_transition.py" restore-only
```

Restore-only sends no MAVLink, reports the actual mode in the samples and verifies safe restoration. Preserve the staging marker and logs. An uncertain first write is not grounds to resend. A 35-minute HOLD acceptance needs its own operator admission.

Raspberry Pi modified — NO. Pixhawk modified — NO. LIVE HOLD TRANSITION — NOT RUN.
