# DAY 30 — підготовка до руху (офлайн, не встановлено)

- `manual-2m/` — ручний прохід 2 м з ізольованою тягою: запис оптичної пози ID23/24/25 наявним валідатором, контрольні точки 0/0,5/1/1,5/2 м, автоматичний аналіз, сервісне вікно CH8 60 с. Процедура: `MANUAL-2M.md`.
- `first-auto/` — перший автономний рух 2 м, ≤0,1 м/с: одне відпускання гальм лише в ARMED, Lua `UGVB_ARMED_ONLY`, допуск без імітації InterlockIO. Процедура та незавершені компоненти: `FIRST-AUTO-2M.md`.

Порядок патчів: `manual-2m/manual-roll.patch` → `first-auto/ugv-brake-armed-only.patch` → `first-auto/first-auto.patch` на встановлений payload `day30-4e59f5a`.

Статус: WIP, NOT DEPLOYED. Pi, Pixhawk, Lua, параметри і служби не змінювались.
