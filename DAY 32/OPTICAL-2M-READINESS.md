# CURSOR | DAY 32

# Готовність офлайн продовження динамічного тесту 2 м

**Дата:** 2026-12-02  
**Обмеження:** алгоритм оптики / карта / калібрування **не** змінювались. Камера, pose-tap install, ExternalNav TX, рух ровера — **ні**.

## Джерела (готові матеріали)

| Матеріал | Де |
|---|---|
| DAY 30 manual-2m пакет | `origin/codex/day31-brakes-integration` · `DAY 30/motion-prep/manual-2m/` (на Cursor tip DAY31 **відсутній у дереві** — брати з Codex ref або окремий sync за допуском) |
| Pose-tap | `DAY 31/pose-tap/` на Codex tip + `pose-tap-stage-manifest.json` |
| Карта ArUco | `marker_map_FINAL_CALIBRATED_23_24_25_*.json` у корені wt / backup_20261028 |
| Критерії | `manual-2m/ACCEPTANCE.md` (Codex): ≤0,10 м вздовж/поперек; yaw ≤5°; gap ≤0,2 с; handoff jump ≤0,10 м |
| DAY 27 сценарій | `DAY 27/mvp-ekf3-xy/first-run/SCENARIO-2M.md` (покриття/коридор ще PENDING historically) |

## Готовність запису / аналізу

| Елемент | Готовність | Примітка |
|---|---|---|
| Запис X/Y/yaw | READY (офлайн аналізатор/рекордери в manual-2m) | Живий прохід не виконувався цим пакетом |
| Reprojection quality | READY у валідаторі v8 pin | Не змінювати без дефекту |
| Marker ID | READY (23/24/25 pins) | |
| Pose validity / freshness | READY (gap tests у 11 OK) | |
| Контрольні точки 0 / 0,5 / 1 / 1,5 / 2 м | READY у ACCEPTANCE | Операторські маркери |
| Бокове відхилення | READY (ліміт 0,10 м) | |
| Похибка дистанції | READY (scale/along-track checks) | |
| Зміна yaw | READY (≤5°) | |
| Handoff між маркерами | READY (тести handoff jump) | |

Офлайн-тести пакета (згідно Codex ACCEPTANCE, 2026-11-30): **11 OK**. На поточній Cursor гілці файли manual-2m потрібно підтягнути з Codex ref перед повторним прогоном unittest локально.

## Коротка карта практичного тесту (майбутнє)

1. Передумови: стійкий етап А, гальма прийняті, C/D ізольовані, окремий допуск на кочення/оптику.  
2. Pose-tap observe-only (`tx_enabled=false`, `sent=0`) — install лише Codex.  
3. Операторські checkpoints 0→2 м уздовж коридору.  
4. Запис Owner optical + аналіз `analyze_manual_2m` → `SECTION_CANDIDATE` або FAIL.  
5. Handoff 23→24 (і 25 якщо у FOV) без стрибка >0,10 м.  
6. Без ARM/тяги; рух лише за допущеною процедурою гальм.

**Вердикт офлайн-готовності документації/аналізу:** READY.  
**Вердикт фізичного запуску:** BLOCKED до приймання гальм + окремого допуску.

КІНЕЦЬ ЗВІТУ CURSOR
