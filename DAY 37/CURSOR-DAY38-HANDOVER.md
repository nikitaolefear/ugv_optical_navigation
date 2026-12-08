# DAY 38 handover

Date written: 08.12.2026.

Continue from the branches below. Do not treat the backup branch as a production candidate, and do not merge it to main without a new acceptance and an operator decision.

## Start here

- Main, unchanged: `da29dd7d69333b7055c2aa26d1040a291973d80e`
- Integration prepared, not merged: `feature/ugv-day37-main-integration` at `b58c025f89b5b7453a05a734441d6294cd6058d4`
- D6.10 candidate: `feature/ugv-day37-stage-d610-final-fixes` at `579595160013dd949bf25b52571f5873ee9bacd6`
- D6.9 FAIL report: `feature/ugv-day37-stage-d69-independent-reacceptance` at `42a388957d6b4de6b8676f6f405207011de0f5ab`
- Development checkpoint: `backup/ugv-day37-20261208-cursor`
- Package: `DAY 37/stage-d610/ugv-stage-cd-d610.zip`, 147982 bytes, `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446`

D6.4 and D6.8 zip files stay sealed.

## Order for DAY 38

1. The operator installs and confirms POWER1.
2. Safe read-only startup.
3. Find why the disk filled again. Do not delete files without a separate authorization.
4. After POWER1, take the sample and watch for 5 minutes.
5. A 35-minute HOLD needs its own authorization. The previous one failed.
6. Independent D6.10 review, in parallel with the hardware preparation. Check the two fail-closed installer windows, the missing mission desk on the HMI stand, the baseline gap for `disarm_control/engine.py`, and `disarm.js` against the existing protocol and the Stage A artifact.
7. Main integration only after that acceptance and an operator decision.
8. Stage B live installation only after every required authorization.

Do not repeat the historical suite unless a new failure names a test.

## Do not carry forward as done

Cursor's D6.10 targeted acceptance is PASS. The day's acceptance is PARTIAL.

Independent D6.10 acceptance is PENDING. Main integration is PENDING. Physical brakes are UNKNOWN. Production velocity is UNCONFIRMED. Reverse stays blocked. POWER1 is PENDING. ExternalNav TX stays OFF.

READY FOR OPERATOR SHUTDOWN is UNKNOWN until the operator confirms the machine.

## Still blocked

LIVE INSTALLATION BLOCKED. LIVE MISSION BLOCKED.

Post-reboot recovery is BLOCKED. The disk was last reported at 2.67 GiB free and 91% used. A USB over-current and a Pixhawk bootloader incident were reported and are not closed here.

Private logs and the Stage B baseline stay on Windows under `C:\Users\user\Documents\UGV-Day37-secure-20261208\` and `C:\Users\user\Documents\UGV-Day36-secure-20261207\pi-baseline`. Do not publish them.
