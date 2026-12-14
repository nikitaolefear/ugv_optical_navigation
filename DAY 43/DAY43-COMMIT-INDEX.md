# DAY43 — індекс комітів і гілок (14.12.2026)

## Активні гілки (НЕ merge у main)

| Гілка | Призначення | SHA |
|-------|-------------|-----|
| `feature/ugv-day43-vesc-commissioning` | Основний commissioning (SERVICE MODE, Lua, MT, fix) | *(tip після final commit — заповнити verify)* |
| `feature/ugv-day43-vesc-hmi` | Offline HMI RTData tablet | `ba86a5038ca38d60013bbb0202d1d5a2ed2c52d8` |
| `backup/ugv-day43-20261214-final` | Фінальний backup tip commissioning | = tip commissioning |

## Ключові коміти commissioning (хронологія)

| SHA | Зміст |
|-----|--------|
| `37d3884` | Owner/nginx bench Motor Test path |
| `4d1aeab` | Блокер RELEASE: FC Lua відхиляє SERVICE=3 |
| `2454eba` | Сумісний ugv_brake.lua SERVICE=3 + service RELEASE |
| `3677788` | Стендовий Motor Test C/D після фізичного RELEASE |
| `884ab75` | Ліміти 15%/5s |
| `0c67155` | Постійний SERVICE MODE + timed permit |
| `f885c25` | Відновлення FC Lua (MAVFTP) + UGVSTOPC1 не форсує APPLY |
| `eb5f14b` | ЕТАП B Motor Test C/D + Owner auto-KEEP |
| *(final)* | Offline fix: no `arming:disarm` під MT permit; журнал; DAY43/44 docs |

## Інші feature DAY43 (збережені)

| Гілка | SHA |
|-------|-----|
| `feature/ugv-day43-guided-rtdata-resolution` | `a018b262b32f3300a1a4487c205b3debda72e525` |
| `feature/ugv-day43-lua-compatibility-fix` | `2c0b048e23f474c4bdc4148244f2d333eb96de46` |
| `feature/ugv-day43-protected-traction-staging` | `b4a6634520338f706dc8d2bd36834d00114b939f` |
| `feature/ugv-day43-vesc-local-duty-limit` | `32300dfcbacf8c6fd4b62a49aee7cacc0261ce1a` |

## Файли виправлення (offline, не на Pixhawk)

- `DAY 43/lua_consumer/ugv_brake_service3.lua` — MT permit без disarm/hold_throttle
- `DAY 43/drive_setup/candidate/live_hold_runner.py` — MT journal
- `DAY 43/drive_setup/candidate/motor_test_journal.py` — схема журналу
- `DAY 43/drive_setup/candidate/install_service_mode_live.py` — installer + journal mapping
- `DAY 43/test_service_mode.py` — 13 offline тестів

## Verify remote (після push)

```
git ls-remote origin feature/ugv-day43-vesc-commissioning
git ls-remote origin backup/ugv-day43-20261214-final
git ls-remote origin feature/ugv-day43-vesc-hmi
```
