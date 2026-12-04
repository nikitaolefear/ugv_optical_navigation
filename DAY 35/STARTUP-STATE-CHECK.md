# ЗВІТ CURSOR | DAY 35 — STARTUP STATE CHECK

**When:** 2026-12-04T09:31:49Z (read-only SSH)  
**Host:** `ugvs2@192.168.110.60:22`  
**Identity:** `C:\Users\user\.ssh\id_ed25519` (content not read/exported)  
**User key FP:** `SHA256:P2jsLdDMsPhLyF9IF9+GKR1v3fd2gZcBk2KCnpCYFrM`  
**Server FP (known_hosts):** `SHA256:p4xLN7mGcFMBcqxBYS9JpcYW5fXP+a1gqG5RJ88q4/M` — matches operator  
**Admission:** Operator confirmed SSH; task authorizes startup check with physical traction isolation and rover fixation.  
**Ref:** `DAY 34/CURSOR-DAY35-HANDOVER.md`, `DAY 34/POST-REPAIR-RUNBOOK.md` step 2  
**Accepted Stage B (unchanged):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Note:** Referenced prior local commit `3e06f17…` was **not** present in this worktree/remotes at check time.

## Results

| Check | Value |
|---|---|
| Windows OpenSSH | **OK** (`BatchMode` + `IdentitiesOnly` + pinned identity) |
| SSH authentication | **OK** (publickey; host key match) |
| Pi uptime / boot ID | **~1310 s** / `dfc91a3b-081e-4fc5-9925-2fa3568aa5fe` (new vs DAY 34 — expected after power cycle) |
| Pixhawk USB | **OK** — Holybro Pixhawk6C `3162:0053`; `/dev/ttyACM0` + `/dev/ttyACM1`; serial by-id present |
| USB over-current | **NONE** in this-boot dmesg/journal USB lines |
| Unexpected USB disconnect/reconnect | **NONE** after initial boot enum (~09:10 local dmesg) |
| FC uptime / reboot | **OK** — `time_boot_ms` ≈ **1312667** (~matches Pi uptime); +2000 ms / 2 s sample; no mid-check reboot |
| HMI service | **active** / `running`; `NRestarts=0` |
| Owner PID | **959** (sole on ACM1) |
| Serial ownership | **sole** — `fuser` `/dev/ttyACM1` → PID **959** only |
| Heartbeat / freshness | **OK** — age ≈ **0.60 s**; attitude **FRESH** |
| Flight mode | **MANUAL** (`pixhawk_mode=0`) |
| ARM status | **DISARMED** |
| Brake PWM | **999 / 999**, `servo_state=FRESH`, `brake_command=APPLY`, `brake_release=HOLD` |
| STOP/Inhibit | **STOP latched**; inhibit `444 root:root` |
| Movement allowed | **false** |
| ExternalNav TX | **OFF** (`tx_enabled=false`, `sent=0`) |
| HTTPS HMI | **OK** — `https://192.168.110.60/login` → **200** with `ugv-ca-v2.crt` |
| Detected defects | **none blocking** (API still lists software `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED` etc. — not USB/FC faults; operator physical isolation per admission) |

## RESULT: PASS

**Ready for Readback/Lua:** YES (requires **separate** operator admission; not started here)

**GitHub push:** DONE — `origin/feature/ugv-day34-autonomous-prep` @ `ac58b14af2a60d007ab3b7160a35655d31d08ed6`  
**Commit SHA:** `ac58b14af2a60d007ab3b7160a35655d31d08ed6`

## Constraints honored

- No new SSH keys / no `authorized_keys` / `sshd` / network changes  
- No service restarts; no Pi / Pixhawk / Lua / VESC changes  
- No Stage B install; no ARM / RELEASE / TX / motion  
- No new code; no Readback/Lua; no 35-min HOLD; no repeat of yesterday’s 5-min window  

КІНЕЦЬ ЗВІТУ CURSOR
