# DAY 34 — Offline software validation report

## A. Repository audit

| Item | Value |
|---|---|
| Starting branch (pre DAY 34) | `feature/ugv-day33-https-restore` @ `9bf8fd0` |
| Working branch | `feature/ugv-day34-offline-validation` |
| Dirty (ignored) | untracked DAY 30 `_tmp_*` / cycle artifacts — **not** committed |
| Accepted Stage B | `58236aa3f0f9617b8a7638d08e29a661df0b56cf` — **available** |
| DAY 33 done | Stage B offline READY; Windows SSH PASS; HTTPS restore `/login` 200; nginx allowlist; network docs |
| DAY 33 open | Live Stage B install; Sigma live card; full Windows `bundle stage`; Pixhawk power hardware |

## B–C summary

See `BASELINE_VERIFICATION.md`, `WINDOWS_E2E_RESULTS.md`, `NETWORK_ACCEPTANCE.md`, `BLOCKERS.md`.

## Safety

| Constraint | Status |
|---|---|
| Raspberry Pi modified | **NO** (SSH/HTTPS read-only / passive) |
| Pixhawk modified | **NO** |
| ExternalNav TX | **0** |
| Motion / ARM / brake / traction commands | **0** |
| Stage B payload changed | **NO** |
| Secrets in GitHub | **NO** |

## Final status block

ЗВІТ CURSOR | DAY 34

- Repository branch: `feature/ugv-day34-offline-validation`
- HEAD SHA: `004462f20e2dd6cf674ab0689183329fe6f89bbf` (docs tip; verify `git rev-parse HEAD` after follow-ups)
- Accepted baseline: `58236aa3f0f9617b8a7638d08e29a661df0b56cf`
- SHA256: PASS (33/33 pin + 9/9 sources); full staged tree BLOCKED
- Windows staged E2E: BLOCKED (no Pi baseline ROOTS)
- Installer sandbox: BLOCKED
- Rollback sandbox: BLOCKED
- Negative tests: PASS (MiniBundle corrupt SHA / missing file / bad manifest + 9/9 interruption)
- SSH: PASS
- WEB HMI: PASS (`/login` 200)
- HTTPS SAN: PASS (`IP:192.168.110.60`)
- CA_KEY_MATCH: UNKNOWN (encrypted keys)
- CA trust: FAIL in Windows store / PASS with explicit `ugv-ca-v2.crt`
- Offline access: PASS (LAN IP HMI without needing internet for page)
- Raspberry Pi modified: NO
- Pixhawk modified: NO
- ExternalNav TX: 0
- Motion commands: 0
- Blockers: see `BLOCKERS.md`
- GitHub branch: `feature/ugv-day34-offline-validation`
- GitHub commit SHA: see remote after push (`git ls-remote`)
- Recommended next step: obtain Pi baseline file copies (or Codex-exported stage tree) for isolated Windows `bundle.stage`/`test_bundle`; confirm Ruijie reservation; unlock CA key match offline with operator password on air-gapped host; resume physical USB power work when parts arrive — still no live Stage B until hardware gate clears.

КІНЕЦЬ ЗВІТУ CURSOR | DAY 34

## Post-repair 5 min (live)

See POST-REPAIR-5MIN-REPORT.md. RESULT **PASS** @ 2026-12-03T15:09:30Z–15:14:30Z; Owner PID 956; FC uptime 8540659→8839660 ms; no USB events in window.
