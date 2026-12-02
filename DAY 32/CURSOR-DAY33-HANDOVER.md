# CURSOR | DAY 32 → DAY 33 HANDOVER

**З:** DAY 32 фінал (`feature/ugv-day32-fc-reboot-safety`)  
**На:** перша сесія DAY 33  
**Читати спочатку:** `CURSOR-FINAL-REPORT.md`, потім цей файл.

| Поле | Значення |
|---|---|
| WD | `C:\Users\user\UGV-Day30\wt` |
| Feature branch | `feature/ugv-day32-fc-reboot-safety` |
| Backup branch | `backup/ugv-day32-20261202-cursor` |
| Secure | `C:\Users\user\Documents\UGV-Day32-secure-20261202` |
| Codex private (Windows) | `...\UGV-Day32-secure-20261202\codex\` |

## Не повторювати без потреби

- Offline BootGuard 20 tests / повний BootGuard review  
- Offline HMI 14 mock scenarios / 23 regression (якщо SHA патча не змінився)  
- Optical 2 m readiness аналіз  

## Перші завдання DAY 33

1. Відновити контекст із фінального SHA feature + backup.  
2. Перевірити інтеграцію HMI-патча Codex у комплект Б (`DAY 32/patches/hmi-failure/INTEGRATION.md`).  
3. Незалежно прийняти оновлений recorder та preflight.  
4. Незалежно прийняти остаточний комплект Б.  
5. Оцінити 5-хвилинне спостереження після зміни живлення (оператор).  
6. Оцінити 35-хвилинний HOLD stability.  
7. Підготувати приймання реального HMI на Sigma.  
8. Прийняти фізичні випробування гальм (стан гальм доти UNKNOWN без feedback).  
9. Після допуску — optical 2 m.

## Обмеження (до явного допуску)

Pi read-only з Cursor, якщо не сказано інакше; без serial / Owner restart / RELEASE / ARM / тяга / STOP unlatch / ExternalNav TX.

КІНЕЦЬ HANDOVER
