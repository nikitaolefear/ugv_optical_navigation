# CURSOR | DAY 31 — RESUME

Не починати DAY 31 з нуля. Не ходити в DAY 27/29/30 working trees.

## Точні координати

| Поле | Значення |
|---|---|
| Робоча директорія | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day31-web-manual-service` |
| Lunch backup | `backup/ugv-day31-20261201-cursor-lunch` @ `e1d92a7eafaca29d61d6c7b27c3fe5c29568b1bd` |
| Пакет nginx/NM для Codex | `47160a88bf51e7c081a10396cd1f6af03c0cf3a5` |
| Codex tip (Stage A preflight) | `0200ad5` на `codex/day31-brakes-integration` (не змінювати цю гілку з Cursor) |

Завжди звіряти: `git rev-parse HEAD` == `origin/feature/ugv-day31-web-manual-service`.

## Безпечна перевірка Git

```powershell
cd C:\Users\user\UGV-Day30\wt
git branch --show-current
git status -sb
git fetch origin
git rev-parse HEAD
git rev-parse origin/feature/ugv-day31-web-manual-service
git log -5 --oneline
```

**Не** робити `reset --hard`, `clean`, force checkout. Untracked у `DAY 30/_tmp*` не чіпати.

## Завершено (Cursor після обіду)

- NM dispatcher hardened (`nm_bind_event.py` + flock); 19 offline tests OK
- Пакет `hmi-nginx-bind` READY для Codex (SHA вище)
- Stage A незалежно: preflight HOLD/DISARMED/APPLY-only у Codex `0200ad5`; повне `ready=true` WAITING

## Залишилось

1. Оператор: Ruijie DHCP reservation `.60` (`DHCP-RUIJIE.md`)
2. TLS SAN `.60` тим самим UGV Local CA (`TLS-STATUS.md`; CA key лише на signing host)
3. Codex: Stage A install після sudo → `check_hold_only ready=true`
4. Codex: install nginx bind з пакета `47160a8…` (окремий допуск)
5. Етап Б WEB MANUAL → фізика В/Г → оптика 2 м

## Файли для швидкого контексту

1. `CURSOR-CHECKPOINT.md`
2. `CURSOR-DAY31-NM-DISPATCHER.md`
3. `CURSOR-DAY31-STAGE-A-INDEPENDENT.md`
4. `patches/hmi-nginx-bind/PACKAGE-FINAL.md`
5. `patches/hmi-nginx-bind/INSTALL-ROLLBACK.md`
6. `OPERATOR-AFTER-LUNCH-CARD.md`

## З якого завдання продовжити

**Cursor:** чекати GitHub-звіт Codex з `check_hold_only`; не дублювати живу діагностику; nginx down ≠ fail Owner.  
**Оператор:** DHCP + CA signing.  
**Codex:** sudo → recovery install; потім окремо nginx з SHA `47160a8…`.

КІНЕЦЬ RESUME
