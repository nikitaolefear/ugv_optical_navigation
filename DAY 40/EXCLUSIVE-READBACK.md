# ЗВІТ CODEX LOCAL | DAY 40 — LIVE EXCLUSIVE READBACK

Дата — 11.12.2026. **EXCLUSIVE READBACK — BLOCKED (NOT RUN). READY FOR HOLD TRANSITION ADMISSION — NO.** Pi SSH і підготовчі gates пройшли. Привілейований крок потребує інтерактивного sudo. `sudo -n /usr/bin/true` завершився кодом 1 з `a password is required`. Повторна read-only перевірка показала Owner PID 969 active/running і відсутність transient unit та його журналу. Owner-down не починався.

- Accepted tool `2031f346a7df1b26d75a3e3dbe48c5a824d859aa`. Windows SHA-256 4/4 і Pi inbox SHA-256 4/4 PASS. Фактичний inbox — `/home/ugvs2/ugv-day40-readback.VgLkjCrQ`. Новий root staging ще не створено, root SHA-256 не виконано.
- Preflight 2026-12-11 09:20:16Z — PASS. Pi boot `405333c7-30c0-45ee-aedb-6fcb3f08fd68`, Owner PID 969, NRestarts 0, sole serial ownership, правильна socket identity й active listener. MANUAL/DISARMED, одиночний HEARTBEAT age 0,655 с, FC uptime 1022158 мс за ATTITUDE і RC_CHANNELS.
- Fresh PWM999/999, STOP true, trusted inhibit, movement false, brake HOLD, web INACTIVE, BRAKE_SERVICE_REQUIRED, reset false, traction BRAKE_HOLD_ONLY, ExternalNav OFF/0. Нових USB events від попереднього DAY40 sample не знайдено, kernel journal доступний, undervoltage 0. /var/tmp мав 3677564928 bytes та 1658384 вільних inode.
- UGVB_APPLY_ONLY та UGVB_SERVICE — UNKNOWN. Параметричних запитів або записів не виконано. POST_RESTORE_60S — NOT RUN. FC/Pi reboot під час readback та readback exit code — N/A, виконання не почалося.
- Приватні докази — `C:\Users\user\Documents\UGV-Day40-secure-20261211\exclusive-readback\`. `preflight.json` SHA-256 `afbaa93933376dbc6084bf967524a005580ac2a05e4afbf7e16f9b7c1db67385`; `staging.json` SHA-256 `d729d1ad21ec45117a2ec050cbdd6358dece8f28f5ad5f8c040755c2f4945a13`. SHA256SUMS збережено на Windows.

## Операторська команда

Виконувати у власному Pi SSH-терміналі з підтвердженими фізичними захистами. Пароль вводити лише у терміналі.

```bash
set -euo pipefail
sudo -v
inbox=/home/ugvs2/ugv-day40-readback.VgLkjCrQ
work=$(sudo mktemp -d /var/tmp/ugv-day40-readback-root.XXXXXXXX)
for f in exclusive_readback.py clear-backend-sock hold_observer.py record_hold_stability.py; do
  sudo install -o root -g root -m 0600 -- "$inbox/$f" "$work/$f"
done
sudo sha256sum -c --strict <<EOF
5383eaaeeef19fb3294eb83994e880f2ba8587a125504d28720345b26e83a3ef  $work/exclusive_readback.py
eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03  $work/clear-backend-sock
ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12  $work/hold_observer.py
38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be  $work/record_hold_stability.py
EOF
test "$(cat /proc/sys/kernel/random/boot_id)" = 405333c7-30c0-45ee-aedb-6fcb3f08fd68
test "$(systemctl show ugv-hmi.service -p MainPID --value)" = 969
test "$(systemctl show ugv-hmi.service -p NRestarts --value)" = 0
printf 'WORK=%s\n' "$work"
py=/opt/ugv-disarm/venv-owner/bin/python
job=ugv-day40-exclusive-readback
rc=0
sudo systemd-run --wait --unit="$job" --property=RuntimeMaxSec=240 \
  --property=TimeoutStopSec=100 "$py" -EsB "$work/exclusive_readback.py" readback || rc=$?
printf 'READBACK_EXIT=%s\n' "$rc"
sudo journalctl -u "$job.service" -b --no-pager
```

Потрібні source 1/1, очікувані обидва параметри, `POST_RESTORE_60S_PASS` і `READBACK_PASS`. За переривання зберегти журнал і WORK, перевірити завершення transient unit та фізичні захисти. Якщо потрібно, запустити прийнятий `restore-only` з того самого WORK без повторного readback. [DAY39 recovery](../DAY%2039/EXCLUSIVE-READBACK-TOOL.md)

**LIVE HOLD TRANSITION — NOT RUN. LIVE INSTALLATION — NOT RUN. LIVE MOTION — BLOCKED.** Pixhawk і production файли не змінено. На Pi записано лише чотири перевірені файли у приватний inbox.
