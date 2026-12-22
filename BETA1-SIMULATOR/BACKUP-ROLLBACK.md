# Backup і rollback — DEMO Beta 1.0

Цей пакет локальний. На Raspberry Pi нічого не встановлюється.

## Backup

1. Зберегти гілку `feature/ugv-beta1-local-simulator` і SHA.
2. Скопіювати каталог `BETA1-SIMULATOR` без `runtime/`.
3. Зафіксувати SHA Backend `feature/ugv-beta1-hmi-backend`.
4. Зафіксувати SHA Frontend, коли CURSOR №1 його опублікує.
5. Зберегти `BETA1-SIMULATOR/SHA256SUMS` і `MANIFEST.md`.

## Rollback

1. Зупинити `run_beta1_demo.ps1` (Ctrl+C).
2. Повернути worktree на попередній SHA симулятора.
3. Видалити локальний `runtime/` лише якщо треба скинути DEMO-журнал.
4. Backend і Frontend відкочувати лише в їхніх гілках, без зміни `main`.

Повторний запуск після rollback знову піднімає лише DEMO.
