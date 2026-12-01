# CURSOR | DAY 31

# Інструкція оператора — DHCP reservation (Ruijie)

**Не змінювати роутер із Cursor / Codex автоматично.** Лише ручні кроки оператора.

## Дані

| Параметр | Значення |
|---|---|
| Wi-Fi | `@Ruijie-s5ED2` |
| Роутер | `http://192.168.110.1/` (або https, як прийнято в UI) |
| Цільова IP Raspberry Pi | `192.168.110.60` |
| MAC wlan0 | `2C:CF:67:AD:5D:F2` |

**Обов’язково:** зарезервувати саме **192.168.110.60** для MAC `2C:CF:67:AD:5D:F2`.

## Конкретні дії оператора

1. З ПК/планшета в тій самій мережі відкрити `http://192.168.110.1/`, увійти як адмін.
2. Знайти розділ **Network → LAN → DHCP** або **Clients / Static IP / Address Reservation / DHCP Binding / IP-MAC Binding**.
3. Додати або виправити правило:
   - MAC: `2C:CF:67:AD:5D:F2` (регістр не важливий)
   - IP: `192.168.110.60`
   - Опис: `ugv-raspberrypi-wlan0`
4. Зберегти / Apply на роутері.
5. Переконатися, що `.60` не зайнятий іншим клієнтом у списку DHCP leases.
6. На Pi DHCP обслуговує **NetworkManager**, не dhcpcd. Після reservation:
   - або дочекатися оновлення lease;
   - або в **окреме погоджене вікно** Codex може зробити `nmcli` renew / reconnect wlan0 / reboot (Cursor цього не робить).
7. Підтвердити на Pi (read-only OK): `ip -4 -o addr show wlan0` → `192.168.110.60/24`.
8. Повідомити Codex/Cursor, що reservation застосовано, **перед** встановленням nginx bind і перевипуском TLS.

## Якщо UI називається інакше

Шукати: «Static IP», «IP-MAC Binding», «DHCP Reservation», «Fixed Address». Головне — прив’язка MAC wlan0 → `.60` у пулі `192.168.110.0/24`.

КІНЕЦЬ ЗВІТУ CURSOR
