# HMI GO/СТАРТ banner (DAY 30)

Оператор біля ровера бачить фазу тесту на планшеті; Cursor на ПК не потрібен для GO.

## Що змінюється
| Компонент | Зміна |
|---|---|
| `/run/ugv-day30-brake-test.json` | Авторитетна фаза: WAIT_START → GO_OPEN → RELEASE_ACTIVE → RECORDING → DONE/ABORTED |
| Owner `owner_bridge` | RELEASE до `GO_OPEN` → `BRAKE_TEST_GO_CLOSED`; APPLY/KEEP без GO |
| HMI `brakes.js` | Банер станів; countdown лише з серверних полів |
| Рекордер | Пише фази; `GO_OPEN` перед оголошенням СТАРТ |

## Не змінюється
Lua, lease 350 мс, RELEASE 15 с, setup timers, inhibit/DISARMED, ELRS, seed-ролі.

## Встановлення
Лише після окремого OK оператора:

```bash
sudo -n bash /home/ugvs2/day30-web-hmi-go-banner/install-web-hmi-go-banner.sh --apply
```

## Перевірки
```bash
python -m unittest test_hmi_go_banner -v
# browser: open patches/web-hmi-go-banner/browser-states.html (title GO_BANNER_PASS)
```
