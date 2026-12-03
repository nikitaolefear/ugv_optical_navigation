# CURSOR → DAY 35 HANDOVER | 03.12.2026

## Control point (end of DAY 34)

- Stage B **SOFTWARE READY**; accepted SHA **unchanged**:  
  `58236aa3f0f9617b8a7638d08e29a661df0b56cf`
- Pixhawk power **replaced by operator**
- POST-REPAIR 5 MIN — **PASS**  
  - 299.5 s, 204/204 OK  
  - USB faults = 0  
  - FC reboot = 0  
  - Owner PID **956**  
  - MANUAL / DISARMED  
  - Brake PWM **999/999**  
  - STOP latched  
  - Movement allowed = **false**  
  - ExternalNav TX = **OFF**
- Parameter readback and Lua — **not yet executed**

## Resume branch / backup

- Work tip: `feature/ugv-day34-autonomous-prep`
- Frozen backup: `backup/ugv-day34-20261203-cursor`
- Post-repair evidence: `DAY 34/POST-REPAIR-5MIN-REPORT.md`, `DAY 34/post-repair-5min/`
- Runbook: `DAY 34/POST-REPAIR-RUNBOOK.md`

## After next rover power-on

1. Short **read-only** current-state check (USB / Owner PID / heartbeat / MANUAL DISARMED / STOP / TX off).  
2. Continue approved sequence **only with separate operator admission per step**:

| # | Operation | Notes |
|---|---|---|
| 1 | Readback parameters + Lua | No Stage B rewrite; confirm APPLY-only / service windows per runbook |
| 2 | 35-minute HOLD control | Use existing hold / recorder tools; abort on USB/FC faults |
| 3 | Install Stage B | Pin `58236aa` only |
| 4 | Physical brake acceptance | Operator physical confirm |
| 5 | Optical 2 m trial | `prep/OPTICAL-2M-CARD.json` + vendor analyze |
| 6 | Autonomous linear FORWARD/REVERSE | Separate admission; VESC ±2% unchanged; motion_gate fail-closed |

## Hard stops (unchanged)

- No ARM / RELEASE / ExternalNav TX / motion without explicit admission  
- Do not change VESC ±2% limits  
- Do not auto-advance stages  
- Do not publish secrets to GitHub  

## Windows private (not GitHub)

`C:\Users\user\Documents\UGV-Day34-secure-20261203\`  
— post-repair JSONL, Pi `/tmp` Day33 logs, HTTPS restore backup copies. See `INVENTORY.txt` there.

## Final tip SHA / backup tip

See remote branch ackup/ugv-day34-20261203-cursor (must match eature/ugv-day34-autonomous-prep tip after DAY 34 final push).
Do not treat in-doc historical checkpoint SHAs as the backup tip.
