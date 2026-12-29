# Локальні fixtures LIVE_CONTROL

Ці JSON потрібні лише для локальних перевірок UI без Backend LIVE Control.
Вони не читають Raspberry Pi, Pixhawk, VESC і не є LIVE-підключенням.
Вони не підтверджують фізичну готовність до руху.

Контракт Cursor №2 прочитано з гілки
`feature/ugv-beta1-backend-live-control` @ `80dba58`
(`LIVE-CONTROL.md`, `live_control_contract()`).
Backend у цій гілці Frontend не змінювався. Транспорт `LIVE` лишається
окремим і не підставляється.

## Поля контракту і fail-closed правила Frontend

1. Окремий профіль HMI: `LIVE_CONTROL`. Це не `DEMO` і не `LIVE_READONLY`.
2. Очікуваний майбутній `transport` = `LIVE_CONTROL`.
3. Поля Backend, які читає Frontend:
   `handshake.backend_ready`, `handshake.owner_ready`,
   `deployment.live_control_ready`, `motion_ready`,
   `protective_command_available`, `command_permissions[action].allowed`,
   `command_permissions[action].reason`.
4. Відсутнє поле означає НЕ ДОЗВОЛЕНО. Немає підстановки `true`.
5. Fixture ніколи не дає `motion_ready` і не відкриває захисний канал.
6. DEMO-кадр у LIVE_CONTROL відхиляється.
7. Готовність до руху і захисний канал розділені.
   ARM, START, PAUSE, RESUME, RESET, SERVICE, APPLY, RELEASE, CANCEL і місії
   вимагають `motion_ready=true` і `command_permissions[action].allowed=true`.
   STOP і DISARM не блокуються лише через відсутність `motion_ready`.
   Вони дозволені лише якщо Backend підтвердив авторизований захисний канал:
   якщо є `command_permissions.STOP|DISARM`, тоді `allowed=true`;
   якщо цього поля немає — лише `protective_command_available=true`.
   Відсутнє поле не дає дозвіл. Поточний Backend Cursor №2 має
   `backend_ready=true`, `owner_ready=false`, `motion_ready=false`,
   `protective_command_available=false` і всі `allowed=false`.
   Якщо канал недоступний, UI показує, що фізичне виконання не підтверджено,
   і вимагає незалежної аварійної зупинки.
8. ACK показується лише якщо його повернув Backend з підтвердженням.
   HTTP-квитанція, `ack=null`, `delivered=false` і fixture не є успішним ACK.
9. Карта для перевірок: фізичні маркери 23/24/25 з read-only профілю Owner.
10. Рух лише прямолінійний уперед або назад. Зміна напрямку лише після повної зупинки.
11. Інженерне PWM у LIVE_CONTROL закрите, доки контракт не дозволить інакше.
12. Поточний локальний Backend Cursor №2 ще не має затвердженого захисного
    каналу: `protective_command_available=false`, STOP/DISARM відхиляються
    `protective_channel_unavailable` з `independent_stop_required=true`.
