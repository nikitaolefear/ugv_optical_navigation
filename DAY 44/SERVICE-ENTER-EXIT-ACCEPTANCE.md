# DAY44 — приймання SERVICE MODE enter/exit після виправлення hold_runner

## Допуск оператора

- Усі силові фази обох двигунів фізично від’єднані.
- Допущено оновлення лише `hold_runner.py` з коміту
  `a6da0b62bb7994684249d52df0562ca688880793`.
- Дозволено: backup, встановлення файла, контрольований restart Owner,
  повтор enter/exit, rollback при помилці.
- Lua, ExternalNav і VESC не змінювалися.
- ARM, RELEASE і Motor Test не виконувалися.

## Виправлення

Коміт `a6da0b62` змінює guard маршруту `/api/service/enter` з локальної
змінної `auto_hold` (NameError у попередньому вікні) на явну перевірку
`--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`.

| Файл | SHA256 |
| --- | --- |
| Кандидат `live_hold_runner.py` / live `hold_runner.py` після install | `1ad54b612871e25517fee81312b88a3315f7724b637a7de724daf056cc1e41f7` |
| Live до оновлення | `08170b09a4c318fe0f5048c469d7d132a8acd086089ebb7b8922f43fa39bc1c4` |

Backup: `/var/lib/ugv-day44-hold-runner.ussv_diq/hold_runner.py.before`

## Live результат

Boot `70186241-b128-4f9c-8ef1-1a6e9358c987`.

1. Backup чинного `hold_runner.py`.
2. Заміна лише
   `/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py`.
3. Restart Owner → PID 62466, єдиний serial owner, HOLD/DISARMED,
   APPLY 999/999, STOP, inhibit, SERVICE inactive.
4. `check-service-enter-exit.py`:
   - тимчасовий WEB MANUAL drop-in;
   - `POST /api/service/enter` → `service_mode=true`, bench enabled;
   - `POST /api/service/exit` → `service_mode=false`, reason `SERVICE_EXIT`;
   - черга Motor Test порожня протягом усього вікна;
   - STATUSTEXT: `UGVB_HOLD_RX WEB_MANUAL …`.
5. Відновлення `current-hold-only` drop-in → Owner PID 62833.

## Захищений HOLD-only після приймання

| Перевірка | Результат |
| --- | --- |
| Owner | active, PID 62833, NRestarts 0 |
| Єдиний serial owner | так |
| HOLD / DISARMED | FRESH |
| APPLY PWM | 999 / 999 |
| STOP / inhibit / movement | true / true / false |
| SERVICE MODE | inactive |
| Drop-in | `--functional-brake-boot-id current-hold-only`, без `VESC_ISOLATED_WEB_MANUAL` |
| Live SHA256 | `1ad54b612871e25517fee81312b88a3315f7724b637a7de724daf056cc1e41f7` |

## Висновок

SERVICE MODE enter/exit: **PASS**

Повернення до захищеного HOLD-only: **ПІДТВЕРДЖЕНО**

GitHub tip: 6f6e40e7472528b194c7ca09b229fd3550858e3b
Acceptance package: 98f6ad5ee7eea241c92165642723dc4e2d165956
