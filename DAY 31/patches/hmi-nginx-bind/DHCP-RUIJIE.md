# CURSOR | DAY 31

# Інструкція оператора — DHCP reservation (Ruijie)

**Не змінювати роутер із Cursor.** Лише ручні кроки оператора.

## Дані

| Параметр | Значення |
|---|---|
| Wi-Fi | `@Ruijie-s5ED2` |
| Роутер | `http://192.168.110.1/` (або https, як прийнято в UI) |
| Raspberry Pi (зараз) | `192.168.110.60` |
| MAC wlan0 | `2C:CF:67:AD:5D:F2` |

**Рекомендація:** зарезервувати саме **192.168.110.60**, якщо адреса вільна для Static IP / Address Reservation.

## Кроки (типовий Ruijie / Reyee web UI)

1. З ПК/планшета в тій самій мережі відкрити `192.168.110.1`, увійти як адмін.
2. Знайти розділ на кшталт **Network → LAN → DHCP** або **Clients / Static IP / Address Reservation / DHCP Binding**.
3. Додати правило:
   - MAC: `2C:CF:67:AD:5D:F2` (або `2c:cf:67:ad:5d:f2`)
   - IP: `192.168.110.60`
   - Опис: `ugv-raspberrypi-wlan0`
4. Зберегти / Apply.
5. Переконатися, що `.60` не зайнятий іншим клієнтом у списку DHCP leases.
6. Після reservation: або дочекатися оновлення lease Pi, або в погоджене вікно Codex зробить `dhcpcd` renew / reboot **лише за окремим допуском** (зараз служби не чіпати з Cursor).
7. Підтвердити на Pi: `ip -4 -o addr show wlan0` → `192.168.110.60`.

## Якщо UI називається інакше

Шукати: «Static IP», «IP-MAC Binding», «DHCP Reservation», «Fixed Address». Головне — прив’язка MAC wlan0 → `.60` у пулі `192.168.110.0/24`.

КІНЕЦЬ ЗВІТУ CURSOR
