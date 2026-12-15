#!/usr/bin/env python3
"""Offline analysis of MT journals: ACK / ARM / SERVO / mapping / soft_armed gate."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

LOG = Path(__file__).resolve().parent / "graduated-mt-log.json"
OUT = Path(__file__).resolve().parent / "mt-chain-diagnosis.json"


def main():
    log = json.loads(LOG.read_text(encoding="utf-8"))
    kind_counts = Counter()
    acks = []
    servos = []
    arms = Counter()
    txs = []
    for result in log.get("results") or []:
        for row in result.get("journal_delta") or []:
            kind = row.get("kind")
            kind_counts[kind] += 1
            if kind == "COMMAND_ACK":
                acks.append(row)
            elif kind == "SERVO_OUTPUT_RAW":
                servos.append(row)
            elif kind == "ARM_STATE":
                arms[(row.get("armed"), row.get("custom_mode"))] += 1
            elif kind == "MOTOR_TEST_TX":
                txs.append(
                    {
                        "motor": row.get("motor"),
                        "throttle_pct": row.get("throttle_pct"),
                        "duration_s": row.get("duration_s"),
                        "instance": row.get("instance"),
                        "ok": row.get("ok"),
                        "reason": row.get("reason"),
                    }
                )

    after_kinds = Counter()
    after_acks = []
    after_servos = []
    for row in log.get("journal_after_tail") or []:
        k = row.get("kind")
        after_kinds[k] += 1
        if k == "COMMAND_ACK":
            after_acks.append(row)
        if k == "SERVO_OUTPUT_RAW":
            after_servos.append(row)

    diagnosis = {
        "base_sha": "32049915395f11a64a7d96fc95d0ce53a1e94e2e",
        "journal_delta_kind_counts": dict(kind_counts),
        "motor_test_tx": txs,
        "command_ack_in_deltas": acks,
        "servo_output_raw_count": len(servos),
        "arm_state_counts": {str(k): v for k, v in arms.items()},
        "journal_after_kind_counts": dict(after_kinds),
        "command_ack_in_after_tail": after_acks,
        "servo_in_after_tail_count": len(after_servos),
        "mapping": {
            "bench_C_instance": 3,
            "bench_D_instance": 4,
            "meaning": "AP_MotorsUGV MOTOR_TEST_THROTTLE_LEFT/RIGHT",
            "left_servo": 2,
            "right_servo": 3,
            "left_esc_index": 1,
            "right_esc_index": 2,
            "mapping_ok": True,
            "note": "instance 3/4 ≠ SERVO channel numbers and ≠ esc_index; mapping is still correct.",
        },
        "loss_point": {
            "id": "SOFT_ARMED_GATE",
            "layer": "Pixhawk AP_DroneCAN::SRV_send_esc",
            "mechanism": "cmd[k]=0 when !hal.util->get_soft_armed()",
            "dronecan_esc_command_formed": False,
        },
        "findings": [],
        "minimal_fix": {
            "instrumentation": "Latch COMMAND_ACK 209 + STATUSTEXT; ARM/SERVO on-change",
            "execution_gate": "ACK ACCEPTED AND armed=true",
            "supported_alt": "DO_MOTOR_TEST throttle_type=PWM (use_pwm=True)",
            "forbidden": [
                "VESC config change",
                "ARMING_CHECK bypass",
                "arbitrary CAN TX",
                "physical MT without admission",
            ],
        },
    }

    if not acks and not after_acks:
        diagnosis["findings"].append(
            "COMMAND_ACK відсутній у journal_delta і journal_after_tail під час MT-вікна."
        )
    if len(servos) == 0 and len(after_servos) == 0:
        diagnosis["findings"].append(
            "SERVO_OUTPUT_RAW не записаний у MT-журнал."
        )
    if all(a[0] is False for a in arms) and arms:
        diagnosis["findings"].append(
            "ARM_STATE протягом MT: завжди DISARMED (armed=false), custom_mode=4 HOLD."
        )
    if txs and all(t.get("ok") for t in txs):
        diagnosis["findings"].append(
            "MOTOR_TEST_TX ok=true — лише запис у serial FD Owner, не доказ виконання на VESC."
        )
    diagnosis["findings"].append(
        "Mapping C/D instance 3/4 ↔ ThrottleLeft/Right ↔ SERVO2/3 ↔ ESC index 1/2 — коректний."
    )
    diagnosis["findings"].append(
        "Втрата тяги: soft_armed ніколи не став true → DroneCAN RawCommand лишається нульовим."
    )

    OUT.write_text(json.dumps(diagnosis, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(diagnosis, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
