# DAY41 — RESTORE HOLD AND FC READBACK

**HOLD BASELINE RESTORED — YES. READY FOR BRAKE SERVICE ADMISSION — NO.** Boot bb644826-93ac-4107-9403-bb0d58db7583. Stage B phase ACCEPTED, freshly read before and after. Installed IPC c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf remained pinned.

- SSH sudo -n true passed using the operator cache. The operator separately confirmed all six readback conditions and later authorized one HOLD transition with protections still in place.
- The accepted DAY40 readback tool passed four artifact hashes and live IPC, hold_runner and launcher pins. Transient service ran from new root staging /var/tmp/ugv-day41-readback-root.n5ia2owZ and exited 0. At 12:47:53 UTC source 1/1 returned UGVB_APPLY_ONLY=1.0 and UGVB_SERVICE=0.0. Owner 972 → 15411, POST_RESTORE_60S_PASS and READBACK_PASS. The tool sends only these two read requests. Additional FC parameters and active Lua files were not read.
- Accepted HOLD transition files matched 5/5. Fresh root staging /var/tmp/ugv-day41-hold-root.tkVf91j9 had no attempt marker before start. One SET_MODE write attempt target 1 mode 4 at 12:49:32 UTC, confirmed by fresh HEARTBEAT 1/1 DISARMED. Owner 15411 → 17157. POST_RESTORE_60S_PASS and HOLD_TRANSITION_PASS at 12:50:35 UTC, exit 0.
- Pinned check_hold_only.py returned ready=true with the approved fresh readback 1 and all checks true. Final sole serial owner 17157, gateway 974, auth 1386. All three active/running, NRestarts=0. HOLD/DISARMED, fresh heartbeat and PWM999/999, trusted inhibit and STOP active, movement/RELEASE blocked, no active RELEASE, ExternalNav OFF/0. Pinned Root CA v2 HTTPS PASS. No brake service activation or parameter write.

## Current-boot endurance and next action

DAY36 §§2–4 put the separate five-minute USB/Pixhawk gate and current-boot ready=true before the 2100-second HOLD window. §§4–5 require that long result for a current-boot HOLD stability claim and Stage B install admission. Stage B is already accepted, so this is not an installation gate to repeat. For physical brake admission the DAY35 §10 condition is stable HOLD after the power fix. Since both boot baselines changed, obtain current-boot stability evidence through the documented sequence before claiming that condition. The separately admitted 60-second transition acceptance has passed. Neither the five-minute nor 35-minute window was run here.

Next operator action: separately admit the five-minute USB/Pixhawk window with fixation, C/D isolation, both brakes physically applied and STOP in reach. Then use the existing DAY36 §2 recorder. From the Windows worktree, the exact command is:

```powershell
$d = Join-Path $env:USERPROFILE 'Documents\UGV-Day41-secure-20261212\startup'
python 'DAY 31/integration/hold_stability_recorder.py' --host ugvs2@192.168.110.60 --identity "$env:USERPROFILE\.ssh\id_ed25519" --duration-s 300 --out "$d\day41-usb-300s.jsonl" --events-out "$d\day41-usb-300s-events.jsonl"
```

Separately close the WEB MANUAL profile evidence gap: active FC Lua and modules with verified SHA, a fresh source-identified readback of all required service parameters, and an approved activation and return procedure. The current confirmed 1/0 profile only supports HOLD-only. See [brake readiness](BRAKE-SERVICE-READINESS.md), [DAY36 runbook](../DAY%2036/POST-POWER1-EXECUTION-RUNBOOK.md) and [DAY35 physical prerequisites](../DAY%2035/STAGE-B-FINAL-INSTALLATION-RUNBOOK.md).

Private Windows evidence: C:/Users/user/Documents/UGV-Day41-secure-20261212/startup/. Readback log SHA256 1ed9bf5c2c4c07a48ca92114d03f5e545264b52fe116bc830e9d78c045411ff8. HOLD transition log SHA256 3311597211eeca9e0eda99e3485f0e96e03a1a50ff5a46fd287397103009aebc. Final checker and HTTPS logs are retained there.

**PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**
