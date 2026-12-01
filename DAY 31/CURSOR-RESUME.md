# CURSOR | DAY 31 — RESUME після сну ноутбука

Не починати DAY 31 з нуля. Не ходити в DAY 27/29/30 working trees.

## Точні координати

| Поле | Значення |
|---|---|
| Робоча директорія | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day31-web-manual-service` |
| Backup branch | `backup/ugv-day31-20261201-cursor-lunch` |
| Останній tip | `git rev-parse HEAD` — має дорівнювати `origin/feature/ugv-day31-web-manual-service` і `origin/backup/ugv-day31-20261201-cursor-lunch` |

Lunch packaging tip перед цим resume-fix: `e8cf836b1f761e5f2abc20f3a31f4e9ff265d532` (або новіший tip після цього коміту — завжди звіряти remote).

## Безпечна перевірка Git

```powershell
cd C:\Users\user\UGV-Day30\wt
git branch --show-current
git status -sb
git fetch origin
git rev-parse HEAD
git rev-parse origin/feature/ugv-day31-web-manual-service
git rev-parse origin/backup/ugv-day31-20261201-cursor-lunch
git log -5 --oneline
```

Очікування: гілка `feature/ugv-day31-web-manual-service`, sync з origin.  
**Не** робити `reset --hard`, `clean`, force checkout. Untracked у `DAY 30/_tmp*` не чіпати.

## Завершено (Cursor)

- WEB MANUAL SERVICE + HMI fixes `3202f9a`
- Рев’ю Codex до `39075bad` READY (етап Б після А)
- Приймальні gates / operator checklist / after-lunch card
- Stage A HMI baseline (nginx down на `.59`)
- Пакет `hmi-nginx-bind` (NM dispatcher, Requires, TLS/DHCP docs) — підготовка READY
- Checkpoint / RESUME / backup branch

## Залишилось (після обіду)

1. Оператор: Ruijie DHCP reservation `.60`
2. Codex: TLS SAN `.60` тим самим CA
3. Codex: install nginx bind
4. Codex: етап А recovery → `ready=true` (якщо ще не PASS)
5. Codex: етап Б WEB MANUAL APPLY-only
6. Оператор: фізика В → Г → оптика 2 м за допусками

## Файли для швидкого контексту

1. `CURSOR-CHECKPOINT.md`
2. `OPERATOR-AFTER-LUNCH-CARD.md`
3. `CURSOR-DAY31-REVIEW-39075bad.md`
4. `CURSOR-DAY31-STAGE-A-BASELINE.md`
5. `patches/hmi-nginx-bind/PACKAGE-FINAL.md`
6. `patches/hmi-nginx-bind/TLS-STATUS.md`
7. `patches/hmi-nginx-bind/DHCP-RUIJIE.md`
8. `INSTALL-ACCEPTANCE-GATES.md`

## З якого завдання продовжити

**Оператор:** DHCP reservation на Ruijie (`DHCP-RUIJIE.md`), паралельно CA key для TLS.  
**Cursor після повернення:** незалежний контроль результатів Codex; не повторювати аудит bind, якщо пакет не змінився.

КІНЕЦЬ RESUME
