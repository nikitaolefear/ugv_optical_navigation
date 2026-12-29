# Локальні fixtures LIVE_CONTROL

Ці JSON потрібні лише для локальних перевірок UI без Backend LIVE Control.
Вони не читають Raspberry Pi, Pixhawk, VESC і не є LIVE-підключенням.
Вони не підтверджують фізичну готовність до руху.

Контракт Cursor №2 для LIVE Control на базі `1c12e2f` відсутній.
Чинний Backend має лише `DEMO` і `LIVE_READONLY`. Транспорт `LIVE` лишається
`503 transport_unavailable`.

## Припущення Frontend до появи контракту

1. Окремий профіль HMI: `LIVE_CONTROL`. Це не `DEMO` і не `LIVE_READONLY`.
2. Очікуваний майбутній `transport` = `LIVE_CONTROL`.
3. Handshake готовності читається лише з явних полів Backend:
   `handshake.backend_ready`, `handshake.owner_ready`,
   `deployment.live_control_ready`, `owner.live_control_ready`.
4. Відсутнє поле означає НЕ ГОТОВО. Немає підстановки `true`.
5. Fixture ніколи не дає `handshake ready`.
6. DEMO-кадр у LIVE_CONTROL відхиляється.
7. Усі фізичні команди, включно зі STOP як командою, заблоковані без handshake.
8. ACK показується лише якщо його повернув Backend. Fixture лишає `ack=null`.
9. Карта для перевірок: фізичні маркери 23/24/25 з read-only профілю Owner.
10. Рух лише прямолінійний уперед або назад. Зміна напрямку лише після повної зупинки.
11. Інженерне PWM у LIVE_CONTROL закрите, доки контракт не дозволить інакше.
12. Назви полів handshake є локальним припущенням Frontend. Якщо Cursor №2
    опублікує інші імена, команди лишаться заблокованими до узгодження.
