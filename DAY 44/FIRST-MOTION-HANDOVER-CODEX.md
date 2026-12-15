# DAY44 — FIRST MOTION handover

Прийнято handover Cursor №2: latest externalnav-brake-compat 816d40796b4d065826a7f7f8bca06aad53cdad5a, startup 88a631f6f4460434dee53af704f424640d96640f, service-mode-lua-verify e41af11bb4e3ec8ad6a3a9e5e48252324c646986. RELEASE 2000/2000 і BRAKES_FREE — попередні докази, не поточний стан.

Pinned SSH та sudo -n PASS. Boot 70186241-b128-4f9c-8ef1-1a6e9358c987. Owner active PID208648, NRestarts0. Свіжі HOLD/DISARMED, APPLY 999/999, STOP true, trusted inhibit присутній, рух false, SERVICE MODE inactive, timed permit відсутній.

MOTION WINDOW заблоковано до активації. DAY 44/evidence/run_motion_window_hung.py виносить trusted inhibit, змінює live gates і для E-STOP повторно виставляє start_traction. Це несумісно з поточним допуском. Додатково фактичний SERVICE duty_abort 0.08, а для FIRST MOTION оператор вимагає 0.02. Це різні контури; підтвердження дієвого контролю фактичного duty 0.02 в MOTION WINDOW відсутнє. Перед окремим фізичним допуском потрібен прийнятий runner, який зберігає inhibit і штатний STOP, підтверджує фактичний duty обох приводів, не переозброюється після зупинки та окремо допускає кожне вікно.

Моторні команди, restart, штатна та аварійна зупинки під час обертання не виконані. VESC не змінювали. Виїзд на підлогу заблоковано. Приватний доказ first-motion-handover-readonly.json SHA256 3c239859bb355268d0e152addb0424f2f4a49f83b47f46dbf8881edd826b0171.
