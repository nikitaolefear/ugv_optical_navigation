# DAY 41 — WEB MANUAL PROFILE TRANSITION

Offline package. No Pi, Pixhawk, parameter write, launcher install, or WEB MANUAL start was performed.

## Why the write order is fixed

`ugv_brake.lua` chooses its branch only when the script starts.

- `UGVB_APPLY_ONLY=1` starts the APPLY-only loop. That loop keeps both outputs at 999. It does not read `UGVB_SERVICE`.
- While that loop is running, clearing `UGVB_APPLY_ONLY` can hand off to `functional_update`. That handoff listens for `UGVBRAKE03`. It does not enter `web_manual_update`.
- `web_manual_update` starts only when the script begins with `UGVB_APPLY_ONLY=0` and `UGVB_SERVICE=3`. After that start, either value leaving the WEB MANUAL pair latches `ready=false` and APPLY until the Lua run ends.
- A running WEB MANUAL script does not return to the APPLY-only loop when the parameters are restored. The next script start does that, and only if `UGVB_APPLY_ONLY` is already 1.

Safe order, derived from that code:

1. HOLD-only to WEB MANUAL: write `UGVB_SERVICE=3` first, confirm it, then write `UGVB_APPLY_ONLY=0` and confirm it. If Lua restarts between those writes, APPLY-only is still 1, so the script stays in APPLY-only.
2. WEB MANUAL to HOLD-only: write `UGVB_APPLY_ONLY=1` first, confirm it, then write `UGVB_SERVICE=0` and confirm it. If Lua restarts between those writes, APPLY-only is already 1, so the script starts APPLY-only.
3. Before the APPLY-only clear, wait 0.40 s with Owner stopped and send no brake packet. The Lua HOLD lease is 350 ms. The handoff also needs a fresh `UGVBRAKE03` HOLD. This tool does not send that packet.

Parameter writes do not move a running script into `web_manual_update`. The baseline has no approved Lua restart executable. This tool does not reboot the FC and does not change `SCR_ENABLE`. After a confirmed parameter window it prints `LUA_RESTART_REQUIRED`. That restart is a separate admission. Until it exists, live WEB MANUAL activation stays closed.

## Executable

`DAY 41/web_manual_profile_transition.py` SHA256 `4907f86546610060d8e81dc899bc6812353cd96094e0851a4a4b0b28eb705f6a`.

It pins `full_fc_readback.py` `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918` and the exclusive-window pins already used by that tool. It requires HOLD mode 4, DISARMED, source `1/1`, one serial owner, and the existing restore path.

Writable names are only `UGVB_SERVICE` and `UGVB_APPLY_ONLY`. Allowed values are the two profiles. The other five parameters are read and must stay unchanged. `LivePort.set_parameter` sends `PARAM_SET`, drains the `PARAM_VALUE` echo from FC `1/1`, and flushes leftover serial. The echo is discarded. Confirmation is two later `PARAM_REQUEST_READ` replies that must match each other and the requested value. A delayed echo, a stale `PARAM_VALUE`, a wrong source, a missing echo, or an interrupted drain leaves the journal `incomplete` and the transition BLOCKED. There is no retry inside the window.

Actions:

- `to-web-manual` requires a clean journal, HOLD-only readback, matching active Lua hashes, and the admission flags.
- `to-hold-only` requires journal phase `parameters_confirmed` and a WEB MANUAL readback.
- `recover-hold-only` restores APPLY-only 1 before service 0 when the journal is unfinished or the pair is partial.

Admission flags, all required: `--profile-transition-admitted`, `--owner-down-admitted`, `--traction-isolated`, `--platform-fixed`, `--independent-stop-reachable`, `--brakes-physically-clamped`. The tool cannot sense the physical facts. A missing flag refuses before the serial window.

The journal is `/var/lib/ugv-day41-profile-transition/intent.json`. An unfinished phase blocks a new forward transition. `RELEASE` stays forbidden for every phase of this tool. The restored Owner remains the current HOLD-only unit, so HOLD-only `RELEASE` still returns `BRAKE_SERVICE_REQUIRED`. Traction permission stays false. Inhibit is not removed. The tool does not ARM, change mode, or start the WEB MANUAL launcher.

## Launcher

`DAY 41/start_web_manual.py` SHA256 `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9` is unchanged.

Accepted Stage B `hold_runner.py` SHA256 `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488` already accepts `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`. That selector also requires `--brake-hold-only`, `--observe-brake-pwm`, `--externalnav-observe-only`, the current `--functional-brake-boot-id`, and the trusted inhibit marker. The candidate launcher passes those flags and reads the boot id from the kernel. It does not pass ARM or ExternalNav TX.

The production launcher `start_hold_only.py` SHA256 `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7` still has no isolated-cycle selector. A second Owner remains forbidden.

Candidate drop-in `DAY 41/zzzz-day41-web-manual.conf` SHA256 `fa4a510ec0a76efc7d6824c7df9412163584c84dd5986aceee804d7c8196e8be` is the current HOLD-only drop-in with only the launcher path changed. Manifest: `DAY 41/WEB-MANUAL-INSTALL-MANIFEST.json`. Neither file is installed.

## Later installation, not this task

Only after a separate admission, and only while the parameter window is not the same action:

1. Confirm HOLD/DISARMED, inhibit, C/D isolation, fixation, both brakes clamped, and STOP in reach.
2. Save the current drop-in outside the drop-in directory.
3. Install the launcher and the candidate drop-in as root, mode 0644.
4. `systemctl daemon-reload`.
5. Start Owner only after the WEB MANUAL parameters are confirmed and the separate Lua restart has been admitted and checked.
6. Confirm argv contains `VESC_ISOLATED_WEB_MANUAL` and the current boot id. If `BRAKE_SERVICE_REQUIRED` remains, stop.

Rollback of the launcher, still without removing inhibit:

1. Keep the rover fixed and the brakes clamped.
2. Stop Owner in the admitted window.
3. Restore the saved HOLD-only drop-in and confirm `start_hold_only.py` is the installed launcher.
4. Remove `start_web_manual.py` only if this admission installed it.
5. `daemon-reload`, start the HOLD-only unit, run `check_hold_only.py`.
6. If the two FC parameters are not HOLD-only, use `recover-hold-only` under its own admission. Launcher rollback does not write FC parameters.

## Operator window, not opened here

Stage the pinned files, verify `SHA256SUMS`, then only after the separate admission:

```bash
sudo systemd-run --wait --unit=ugv-day41-profile-transition \
  --property=RuntimeMaxSec=300 --property=TimeoutStopSec=100 \
  /opt/ugv-disarm/venv-owner/bin/python -EsB "$work/web_manual_profile_transition.py" \
  to-web-manual --profile-transition-admitted --owner-down-admitted \
  --traction-isolated --platform-fixed --independent-stop-reachable \
  --brakes-physically-clamped
```

PASS for this parameter window is `OWNER_RESTORED`, `POST_RESTORE_60S_PASS`, `PROFILE_PARAMETERS_PASS`, `LUA_RESTART_REQUIRED`, and `RELEASE_FORBIDDEN`. It is not WEB MANUAL admission. On failure keep the journal and run `recover-hold-only` with the same admission flags. Do not repeat the failed write automatically.

Return uses `to-hold-only` with the same flags after the physical clamp is confirmed again.

## Offline tests

`python -m unittest test_web_manual_profile_transition.py test_full_fc_readback.py` — 22 tests, PASS. No serial port was opened.
