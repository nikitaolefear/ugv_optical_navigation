# DAY 42 HANDOVER — 12.12.2026

DAY41 is closed for documentation. Live motion remains BLOCKED. Do not start DAY42 with a repeated Stage B, WEB MANUAL, MAVFTP, or SD inventory audit.

## Start here

1. `DAY 41/DAY42-FIRST-MOTION-CRITICAL-PATH.md`
2. `DAY 41/DAY42-HARDWARE-REQUIREMENTS.md`
3. `DAY 41/DAY41-COMMIT-INDEX.md`
4. `DAY 41/SD-LUA-INVENTORY-OPERATOR-RUNBOOK.md` only after the card reader and hardware write-block are present.
5. CURSOR №2 handover on `96164f74be12c864a1a490d2c07b646319862adf`: `DAY 41/CURSOR2-DAY42-HANDOVER.md`

## Current live baseline, last snapshot 12.12.2026 16:11 UTC

Pi boot `bb644826-93ac-4107-9403-bb0d58db7583` was unchanged. Owner PID 125125. HOLD/DISARMED. STOP latched. Inhibit present. Movement blocked. PWM 999/999 fresh. ExternalNav TX off, sent 0. Sole serial owner 125125. Physical brake clamp still needs operator confirmation.

If DAY42 starts after a power cycle, this snapshot does not transfer. Take a new short startup check first.

## Practical order

1. Startup check for the actual boot.
2. SD inventory only after hardware appears.
3. Physical brakes.
4. Traction independent acceptance and remaining integration blockers.
5. Separate installation admissions.
6. Optical 2 m calibration.
7. First controlled HOME → 2 m → stop → HOME, duty ±0.02, no turns, STOP terminal, no auto-resume.

## Do not

- Merge `main`.
- Treat offline traction or SD method acceptance as live motion PASS.
- Power down Pixhawk for SD inventory without reader and write-block.
- Release brakes or remove inhibit without a new admission.
- Re-run 5MIN USB or 35MIN HOLD on the same unchanged boot unless a new technical reason appears.

Windows evidence: `C:\Users\user\Documents\UGV-Day41-secure-20261212\`
