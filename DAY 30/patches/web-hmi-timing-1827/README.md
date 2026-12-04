# WEB HMI + timing fix (після 18:27 INCONCLUSIVE)

**Статус:** офлайн-патч готовий. **Live-встановлення — лише після окремого погодження.**  
Фізичний RELEASE / ARM / тяга — заборонені цим пакетом.

## Діагноз 18:27

1. **Таймінг:** рекордер стартував isolated-профіль на GO−23 с при `setup_s=30` → після СТАРТ лишалось ≈7 с; Owner завершив `BENCH_WINDOW_EXPIRED` від `setup_deadline` без `BENCH_RELEASE`.
2. **HMI:** кнопки стартують `disabled` у HTML. `RELEASE` гаситься будь-яким `release_blocker !== null`; `APPLY` — при `!apply_available` або збої `/api/pixhawk/brakes/status` (`render(null)` → обидві неактивні). Серверні гейти (`pixhawk.brakes`, Owner blocker, `BRAKE_PWM_UNCONFIRMED`) **не обходяться**. У HOLD-only очікувано: RELEASE = `BRAKE_SERVICE_REQUIRED`; APPLY має бути доступний за наявності дозволу й живого API.

## Зміни (мінімальні)

| Компонент | Зміна |
|---|---|
| `bench_brake_link.py` | Для WEB: `setup_deadline` армується на першому `BENCH_READY` (boot не з’їдає вікно оператора). Прострочений дозвіл не поновлюється. |
| `owner_bridge.py` | `setup_remaining_s`, `release_remaining_s`, `apply_blocker` у `web_brake`. |
| `telemetry_bridge.py` | Проброс remaining / apply_blocker; PWM-гейт збережено. |
| `brakes.js` | Окремі причини disabled для RELEASE і APPLY; показ залишку вікна; явний `BRAKE_STATUS_UNAVAILABLE`. APPLY не залежить від `release_blocker`. |
| `web_no_elrs_physical_cycle.py` | `PROFILE_LEAD_S=16`; СТАРТ лише якщо `setup_remaining_s ≥ 20`; без старту на GO−23. |

Інваріанти: lease **350 мс**, absolute RELEASE **15 с**, STOP/APPLY, inhibit, без auto-RELEASE.

## Офлайн перевірка

```bash
export PYTHONPATH="/path/to/payload:/path/to/DAY30"
python -m unittest test_hmi_timing_1827 test_web_command_chain test_web_ready_blocker -v
```

## Live (після погодження)

1. Backup Owner/HMI/recorder/telemetry_bridge.  
2. Встановити payload; cache-bust `brakes.js?v=…`.  
3. READY-зонд без RELEASE; перевірити текст причин на HMI в HOLD-only.  
4. Фізичний цикл — окремий час і дозвіл.
