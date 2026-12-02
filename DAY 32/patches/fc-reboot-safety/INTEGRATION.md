# CURSOR | DAY 32

# Інтеграція FC reboot safety у Owner (для Codex / етап Б)

**Пакет:** `DAY 32/patches/fc-reboot-safety/`  
**Install на Pi:** ні (лише офлайн; інтегрує Codex у пакет Б).  
**Не** змінює INITIAL_MODE, nginx, оптику.

## Залежні файли (ціль на Pi / payload)

| Файл | Зміна |
|---|---|
| `owner/web_hmi/pixhawk_telemetry.py` (або еквівалент у `day30-4e59f5a` payload) | У `ingest` для прийнятого autopilot HEARTBEAT (і за бажанням SYSTEM_TIME): викликати `BootGuard.observe(time_boot_ms)`; при `reboot` → `heartbeat_safety_serial += 1`, `owner_lost()`, clear message/diagnostics cache (існуючі шляхи) |
| Споживачі lease/permit | Уже читають `heartbeat_safety_serial` (`web_manual_link.ready_epoch`, BrakeLink epochs). Після bump мають скасувати permit — перевірити staging |
| `DAY 31/patches/web-manual-service/.../web_manual_link.py` | Конфлікт малоймовірний, якщо лише telemetry змінюється; звірити rebase на `39075bad` |

## Файли пакета

- `fc_boot_guard.py` — логіка  
- `test_fc_boot_guard.py` — сценарії 1–12  
- `test_permission_invalidation.py` — доведення, що serial bump чистить permit/lease/session  
- `SHA256SUMS`  
- `README.md`, цей `INTEGRATION.md`

## Конфлікти з `39075bad`

- Патч **не** перетинається з Lua/`ugv_brake.lua`, HMI `brakes.js`, nginx.  
- Можливий текстовий конфлікт лише якщо `39075bad` / Stage B уже змінює той самий регіон `pixhawk_telemetry.ingest`. Тоді вручну вставити `BootGuard` поруч із існуючим ARM/gap bump.  
- `control_authority.py` / `web_manual_link.py` з WEB MANUAL **не** потребують змін, якщо telemetry bump гарантований — саме тому інтеграційні тести моделюють споживачів через `ControlSession`.

## Мінімальний фрагмент (псевдокод)

```python
# inside Reader.__init__
self._boot_guard = BootGuard()

# inside ingest, after source accepted as autopilot HEARTBEAT:
boot = getattr(msg, 'time_boot_ms', None)
result = self._boot_guard.observe(boot, sysid=source[0], compid=source[1])
if result['reboot']:
    self.heartbeat_safety_serial += 1
    if self.owner_lost is not None:
        self.owner_lost()
    # clear stale caches the same way USB disconnect does
```

## Тести перед handoff

```text
cd "DAY 32/patches/fc-reboot-safety"
python -m unittest test_fc_boot_guard.py test_permission_invalidation.py
```

Очікування: **20 OK**.

КІНЕЦЬ
