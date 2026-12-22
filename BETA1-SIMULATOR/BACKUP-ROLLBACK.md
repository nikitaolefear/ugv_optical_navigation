# Backup і rollback — DEMO Beta 1.0

Цей пакет локальний. На Raspberry Pi нічого не встановлюється.

## Backup

1. Зберегти гілку `feature/ugv-beta1-local-simulator` і SHA.
2. Скопіювати каталог `BETA1-SIMULATOR` без `runtime/`.
3. Зафіксувати SHA Backend `0846a153059889773b31cd35abc7e8f058725842`.
4. Зафіксувати SHA Frontend `a255213ed4e83ed31ead5b30a1a12574d04f2ebf`.
5. Зберегти `BETA1-SIMULATOR/SHA256SUMS` і `MANIFEST.md`.

## Rollback

1. Зупинити `run_beta1_demo.ps1` (Ctrl+C).
2. Повернути worktree на попередній SHA симулятора.
3. Видалити локальний `runtime/` лише якщо треба скинути DEMO-журнал.
4. Backend і Frontend відкочувати лише в їхніх гілках, без зміни `main`.
5. Якщо порт `5051` знову потрібен офіційному `python -m beta1`, запускати його окремо після зупинки інтегрованого DEMO.

Повторний запуск після rollback знову піднімає лише DEMO.
