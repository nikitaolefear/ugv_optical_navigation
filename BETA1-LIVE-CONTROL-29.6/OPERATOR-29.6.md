# OPERATOR · CURSOR №1 / №29.6 · LIVE Backend + HMI

## Порядок встановлення

Лише після:

1. Combined **29.4**
2. Owner Ready **29.5**
3. Gateway LIVE **29.4**
4. Існуючий LIVE Control stack (`/opt/ugv-beta1-control`, HTTPS **8445**, loopback **5053/8767**)

## Що додає 29.6

- Стандартний Backend `start_backend:create_control_app()` з `install_mission_api` / `LiveBridge`
- Транспорт команд через Gateway LIVE socket `/run/ugv-command/live.sock`
- HMI на `/api/beta1` (без окремого test-only API в проді)
- Operator: Bearer `BETA_OPERATOR` + tablet operator login; observer: nginx proof headers
- Бібліотека місій / `plan` для operator **без** `motion_ready`; фізичні команди fail-closed до admission
- systemd drop-in `live-gateway-29.6.conf` (`BETA1_LIVE_GATEWAY=1`)
- Опційно: `sudo sh ugv-beta1-live-control-autostart.sh --apply` для autostart wants links

## Codex (не цей пакет)

У `operator.env` або drop-in, коли допущено:

- `BETA1_GATEWAY_UID`, `BETA1_LIVE_GID`
- `BETA1_LIVE_COMMANDS=1`, `BETA1_LIVE_PROTECTIVE=1` лише після фізичного admission
- Gateway daemon з `--enable-live` для write ops

## На Pi

```sh
python3 ugv-beta1-live-control-29.6-install.sh --verify
sudo python3 ugv-beta1-live-control-29.6-install.sh --preflight
sudo python3 ugv-beta1-live-control-29.6-install.sh --apply
sudo python3 ugv-beta1-live-control-29.6-install.sh --status
```

Autostart (окремо, після успішного apply):

```sh
sudo sh /opt/ugv-beta1-control/BETA1-LIVE-CONTROL/ugv-beta1-live-control-autostart.sh --preflight
sudo sh /opt/ugv-beta1-control/BETA1-LIVE-CONTROL/ugv-beta1-live-control-autostart.sh --apply
```

## Rollback

```sh
sudo python3 ugv-beta1-live-control-29.6-install.sh --rollback
```

Відновлює файли з `/var/tmp/ugv-beta1-live-control-29.6-backup`, прибирає drop-in, перезапускає лише backend/frontend. Owner не чіпається.

## Acceptance (fail-closed)

- `GET /api/beta1/state`: `transport=LIVE_CONTROL`, `motion_ready=false`, `ack=null` без Codex admission
- Observer: GET state OK; POST `/commands` → 403
- Operator: місії/plan OK; ARM/START → 503 до admission + READY nav-boot
- ACK IPC ≠ фізичне виконання