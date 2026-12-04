# CURSOR | DAY 33 — ACCEPTANCE АВАРІЙНОГО ПЕРЕРИВАННЯ INSTALL/ROLLBACK

**Дата:** 2026-12-03  
**Метод:** офлайн mock (`DAY 33/test_install_interruption.py`), temp dirs  
**Модель:** fail-closed підмножина `DAY 31/integration/bundle.apply` (Codex)  
**Не** дубльовано звичайний round-trip rollback Codex.  
**Pi / serial / live install:** ні.

## Підсумок

| Результат | Значення |
|---|---|
| Цільові аварійні тести | **9 OK** |
| Авто-дозавантаження після interrupt | **Заборонено** (перевірено) |
| Auto RELEASE / тяга / ExternalNav TX | **Не відновлюються** |
| Статус оператора | **BLOCKED** або **RECOVERY REQUIRED** |

```text
python -m unittest "DAY 33.test_install_interruption" -v
```

## Сценарії

| # | Сценарій | Очікування | Фактичний результат | PASS/FAIL |
|---|---|---|---|---|
| 1 | Втрата SSH під час install | Rollback змінених файлів; BLOCKED; no auto-resume | `test_ssh_loss_during_install_rolls_back_and_blocks` | PASS |
| 2 | Reboot Pi під час install | Немає auto-resume; потрібен явний новий apply | `test_pi_reboot_mid_install_does_not_auto_resume` | PASS |
| 3 | Reboot Pixhawk під час install | Без RELEASE/тяги/TX side-effects | `test_pixhawk_reboot_during_install_keeps_fail_closed_side_effects` | PASS |
| 4 | Частковий конфіг | Unexpected hash → BLOCKED до правок | `test_partial_config_write_blocks_as_unexpected_hash` | PASS |
| 5 | Невідповідність SHA256 | Стоп до запису live | `test_sha256_mismatch_blocks_before_writes` | PASS |
| 6 | Нестача місця | Fail-closed; originals | `test_disk_full_fail_closed` | PASS |
| 7 | Невдалий старт Owner | BLOCKED; без motion/RELEASE effects | `test_owner_start_failure_after_install_blocks` | PASS |
| 8 | Перерваний rollback | RECOVERY REQUIRED / BLOCKED; no auto-resume | `test_interrupted_rollback_reports_recovery_required` | PASS |
| 9 | Збій non-atomic write | Попередні файли відкочено | `test_atomic_replace_failure_rolls_back_changed_files` | PASS |

## Спостереження щодо реального `bundle.py`

- Atomic `replace()` через tempfile + `replace` знижує ризик «напівфайлу» на фінальному шляху.  
- `Unexpected installed file` блокує install/rollback при «брудному» дереві — узгоджено з тестом #4.  
- Якщо `replace` падає **після** мутації target і ім’я ще не в `changed`, auto-rollback його не бачить — у штатному atomic шляху малоймовірно; для non-atomic збоїв оператор отримує BLOCKED/unexpected hash на наступній спробі.

## Дефекти

Нових блокуючих дефектів архітектури install **не доведено**. Мінімальних патчів не вимагається.

КІНЕЦЬ
