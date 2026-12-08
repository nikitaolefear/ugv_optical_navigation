# DAY 36 — Post-POWER1 execution runbook

**Date:** 2026-12-07  
**POWER1 installation:** **PENDING**  
**Hardware acceptance:** **PENDING**  
**Previous 35-min HOLD:** **FAIL** (not cleared)  
**LIVE INSTALLATION:** **BLOCKED**

Every command below waits for its own operator admission. None of them is run by this preparation. VESC stays at ±2%. ExternalNav TX stays off. No ARM, RELEASE, or motion in the power and HOLD sections.

Tools already in the tree:

- `DAY 31/integration/hold_stability_recorder.py` — short sample and the 5-minute window. Default host `ugvs2@192.168.110.60`. `--duration-s 0` is one sample. Output stays on Windows.
- `DAY 31/integration/record_hold_stability.py` — the 35-minute recorder. It refuses a window under 1800 s. It passes only while mode is HOLD (4), DISARMED, PWM 999/999, STOP latched, movement blocked, TX off, and `sent=0`.
- `DAY 31/hold-only-recovery/check_hold_only.py` — HOLD admission read. `ready=true` is the pass line.
- Brake card: `DAY 31/OPERATOR-ACCEPTANCE-CHECKLIST.md`, with `DAY 31/WEB-MANUAL-ACCEPTANCE.md` and stage В of `DAY 31/INSTALL-ACCEPTANCE-GATES.md`.

Private output directory, already used for DAY 36: `C:\Users\user\Documents\UGV-Day36-secure-20261207\`.

## 0. Still required before the first command

Operator confirms POWER1 is installed, what cable or port changed, VESC C and D are physically disconnected, the platform is fixed, STOP is in reach, and both brakes are physically APPLY. A missing confirmation stops the sequence. The DAY 36 startup check did not collect those answers.

## 1. Short check after the power-module change

One read-only sample. This does not start HOLD and does not clear the old HOLD FAIL.

```powershell
python "DAY 31/integration/hold_stability_recorder.py" --duration-s 0 --out "C:\Users\user\Documents\UGV-Day36-secure-20261207\post-power1-sample.jsonl"
```

Pass for this sample: one Pixhawk6C, Owner active and the sole ACM owner, heartbeat fresh, DISARMED, brake PWM 999/999, `stop_latch=true`, `movement_allowed=false`, `tx_enabled=false`, `sent=0`, no new over-current or disconnect in the kernel tail. `vcgencmd` throttling is the Pi flag only. It does not prove the Pixhawk power rail.

If Owner is inactive or another process owns the serial port, record that and stop. Do not start a service from this step.

## 2. Five-minute USB / Pixhawk window

Separate admission. Same recorder as the DAY 34 post-repair window.

```powershell
python "DAY 31/integration/hold_stability_recorder.py" --duration-s 300 --out "C:\Users\user\Documents\UGV-Day36-secure-20261207\post-power1-300s.jsonl" --events-out "C:\Users\user\Documents\UGV-Day36-secure-20261207\post-power1-300s-events.jsonl"
```

Pass: no `usb_over_current`, no `usb_disconnect`, no `usb_reconnect_or_tty_change`, no Owner PID change, heartbeat age stays within 1.5 s, protections unchanged (STOP latched, movement blocked, TX off, brake release unchanged). A fail here stops the sequence. The old 35-minute FAIL remains on the record even if these five minutes pass.

## 3. HOLD admission

`check_hold_only.py` reads the running Owner. It does not change mode. On 2026-12-07 startup the mode was MANUAL (0). This check passes only in HOLD (4) and DISARMED, with fresh heartbeat, PWM 999/999, STOP latched, `reset_available=false`, release blocked, movement blocked, TX off, and `sent=0`.

If `UGVB_APPLY_ONLY` is already fresh in Owner diagnostics, the value there wins. Add the operator flag only after a separate read-only Pixhawk read has shown 1:

```bash
sudo python3 -B check_hold_only.py --operator-apply-only-readback 1
```

Run that from the directory that contains `check_hold_only.py` and `start_hold_only.py` (`DAY 31/hold-only-recovery` in the accepted source tree). Pass is `ready=true` and every check true. `active` alone is not a pass.

A transition MANUAL → HOLD is not this command. The staff path used on 2026-12-04 was one `stop_latch_test.hold_bench.hold_sender` SET_MODE custom_mode=4, inside an exclusive window, after its own admission. In-service Owner does not send that SET_MODE. Do not repeat it from this runbook.

Stale socket, still true of the current deployment: after Owner stop the path `/run/ugv-pixhawk-control/backend.sock` can remain with no listener. The 2026-12-04 admission cleared it before start. The accepted Stage B IPC reclaim is not installed. Clearing the socket is a live change and needs the same admission as the service stop. Do not clear it during the read-only samples.

## 4. Thirty-five-minute HOLD recorder

Start only after section 3 has `ready=true` on this boot, the five-minute window passed, and the operator admits this window. The recorder fails closed if mode is not HOLD, if a USB event appears, if FC uptime goes backwards, or if protections drop.

```powershell
python "DAY 31/integration/record_hold_stability.py" ugvs2@192.168.110.60 "C:\Users\user\Documents\UGV-Day36-secure-20261207\hold-2100.jsonl" --seconds 2100
Get-FileHash -Algorithm SHA256 "C:\Users\user\Documents\UGV-Day36-secure-20261207\hold-2100.jsonl"
```

The script counts the window from the first clean sample and requires at least 1800 s. Pass prints `PASS: read-only sample window completed`. Any printed `FAIL:` stops the sequence. Write the start time, end time, file SHA256, and the operator’s physical notes next to the file. Do not leave a copy on the Pi.

What this window already covers, so it is not a second tool: USB over-current, USB disconnect, Pixhawk bootloader re-entry, FC uptime regression, DISARMED, PWM 999/999, STOP latch, inhibit, `movement_allowed=false`, ExternalNav `tx_enabled=false` and `sent=0`.

## 5. Admission to Stage B install

All of the following, from `DAY 35/STAGE-B-FINAL-INSTALLATION-RUNBOOK.md` section 1:

1. Software package remains the accepted zip. Integrity on this tree matches `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`.
2. POWER1 accepted by the operator, and the new USB window has no over-current, disconnect, or FC reboot.
3. This boot’s HOLD admission and this 2100 s recorder both PASS. The 2026-12-04 FAIL does not count.
4. Read-only baseline in `DAY 36/STAGE-B-STAGING-PREPARATION.md` matches, then `stage` plus `sha256sum -c --strict` reports 35/35.
5. Written admission titled Stage B live install. Traction still isolated. No ARM, RELEASE, TX, or motion in that window.

Missing any line: installation stays blocked. Install and rollback commands are in the staging note. They are not repeated as an action here.

## 6. Physical brake acceptance after a successful install

Do not start this section in the install window. It needs a later admission titled **physical brake acceptance**, plus install PASS and the section 8 post-install checks of the Stage B runbook. Traction stays isolated. VESC ±2% stays unchanged. PWM is the command, not proof that a mechanism moved.

Use `DAY 31/OPERATOR-ACCEPTANCE-CHECKLIST.md`. Short order:

1. Operator signs isolation of VESC C and D, mechanical fixation, both mechanisms visible, and STOP in reach.
2. Tablet: server up, Owner up, telemetry fresh, command ЗАТИСНУТО. A screen line «Фізична ізоляція не підтверджена» is acceptable when the operator has checked C and D by hand.
3. APPLY. Operator confirms the left mechanism and the right mechanism each clamped.
4. One RELEASE. Operator confirms left and right each released. Hold longer than 15 s only under this same admission. Watch both sides the whole time.
5. APPLY again. That press is STOP. Command returns to ЗАТИСНУТО. Record the time until the left mechanism clamps and the time until the right mechanism clamps.
6. Repeat the APPLY/RELEASE pair once. Both sides must match. Asymmetry is FAIL.
7. On a later RELEASE, drop tablet Wi-Fi, then in a separate pass press APPLY. After Wi-Fi returns the command stays ЗАТИСНУТО with no new RELEASE. Confirm both mechanisms are clamped.
8. Browser close, screen lock, and reload must not produce a new RELEASE. Confirm both mechanisms stay clamped.

Abort on motion, loss of isolation, one side not following the other, or an unavailable STOP. Press APPLY, keep the platform fixed, and do not continue without a new admission. Manual movement along the markers is a further admission after this card passes. It is not part of this section.

## Abort for the power and HOLD sections

New over-current or disconnect, FC reboot, ARM, an active RELEASE, `movement_allowed=true`, `tx_enabled=true`, or loss of the operator’s physical confirmation. Leave the platform fixed and do not install Stage B.
