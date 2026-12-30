# REPORT · CURSOR №1 / №29.4 · Gateway

Низькорівнева реалізація Gateway. Pi не змінювався.

## Проблема

`/opt/ugv-disarm/package/disarm_control/gateway.py` `main()` мав один legacy ingress UID. Gateway IPC приймав payload лише для `MISSION_STATUS` і не маршрутизував ARM / MISSION_PREVIEW / MISSION_REQUEST / MOTION_*.

## Рішення

- збережено legacy ingress, `--enable-disarm`, inhibit і єдиний Owner
- додано окремий UID-обмежений LIVE ingress
- явна маршрутизація STATUS, ARM, DISARM, MISSION_PREVIEW, MISSION_REQUEST, MOTION_START, MOTION_PAUSE, MOTION_RESUME, MOTION_STOP, MOTION_STATUS
- універсального проксі немає
- записи LIVE вимагають `--enable-live`
- MOTION_STOP лишається доступним, коли START вимкнений

## Тести

```
python BETA1-GATEWAY-LIVE-29.4/ugv-beta1-gateway-live-installer.py verify
python BETA1-GATEWAY-LIVE-29.4/tests/test_gateway_live_29_4.py -v
wsl -d Ubuntu-24.04 -- python3 .../test_gateway_live_29_4.py -v
```

Windows: 2 OK, Unix skip. WSL: 3/3 OK, включно з Unix IPC до тестового Owner.

Інсталятор SHA256: `8db7dbaf22c1b096e0ef32990fc2ac706bf3fc801bb4a47c2cbe122d2110c578`

Контракт для Cursor №2: `GATEWAY-LIVE-IPC.md`.
