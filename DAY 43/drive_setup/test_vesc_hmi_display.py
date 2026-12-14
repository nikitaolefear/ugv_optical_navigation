"""Offline tests for tablet VESC RTData display mapping. No serial open."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from vesc_hmi_display import (  # noqa: E402
    DUTY_CLAMP,
    DRIVE_STATUS_FAULT,
    DRIVE_STATUS_IDLE,
    DRIVE_STATUS_TRACTION,
    DRIVE_STATUS_UNAVAILABLE,
    duty_exceeds_clamp,
    duty_to_percent,
    drive_status,
    enrich_drive,
    enrich_rtdata_snapshot,
)


def fresh_drive(**overrides):
    base = dict(
        state="FRESH",
        side="left",
        vesc_id=2,
        duty=0.0,
        rpm=0.0,
        voltage_v=64.0,
        motor_current_a=0.0,
        battery_current_a=0.0,
        fault_code=0,
        age_s=0.4,
    )
    base.update(overrides)
    return base


class DisplayMappingTests(unittest.TestCase):
    def test_duty_percent_and_exceedance(self):
        self.assertAlmostEqual(duty_to_percent(0.02), 2.0)
        self.assertAlmostEqual(duty_to_percent(-0.025), -2.5)
        self.assertFalse(duty_exceeds_clamp(0.02))
        self.assertFalse(duty_exceeds_clamp(-0.02))
        self.assertTrue(duty_exceeds_clamp(0.0201))
        self.assertTrue(duty_exceeds_clamp(-0.03))
        self.assertEqual(DUTY_CLAMP, 0.02)

    def test_status_priority_unavailable_fault_idle_traction(self):
        self.assertEqual(drive_status(None), DRIVE_STATUS_UNAVAILABLE)
        self.assertEqual(drive_status(dict(state="STALE", duty=0, rpm=0, fault_code=0)), DRIVE_STATUS_UNAVAILABLE)
        self.assertEqual(drive_status(fresh_drive(fault_code=3, duty=0.01, rpm=100)), DRIVE_STATUS_FAULT)
        self.assertEqual(drive_status(fresh_drive(duty=0.001, rpm=5)), DRIVE_STATUS_IDLE)
        self.assertEqual(drive_status(fresh_drive(duty=0.01, rpm=0)), DRIVE_STATUS_TRACTION)
        self.assertEqual(drive_status(fresh_drive(duty=0.0, rpm=80)), DRIVE_STATUS_TRACTION)

    def test_enrich_adds_tablet_fields_without_second_owner(self):
        left = enrich_drive(fresh_drive(duty=0.03, rpm=120, fault_code=0, age_s=0.2))
        self.assertAlmostEqual(left["duty_pct"], 3.0)
        self.assertTrue(left["duty_exceeds_clamp"])
        self.assertEqual(left["drive_status"], DRIVE_STATUS_TRACTION)
        self.assertIn("Свіжа", left["freshness"])
        snap = enrich_rtdata_snapshot({
            "left": fresh_drive(),
            "right": fresh_drive(side="right", vesc_id=1, duty=-0.04, rpm=10, fault_code=0),
            "second_serial_owner": False,
        })
        self.assertEqual(snap["left"]["drive_status"], DRIVE_STATUS_IDLE)
        self.assertTrue(snap["right"]["duty_exceeds_clamp"])
        self.assertEqual(snap["right"]["drive_status"], DRIVE_STATUS_TRACTION)
        self.assertTrue(snap["hmi_display"]["owner_untouched"])
        self.assertTrue(snap["hmi_display"]["lua_untouched"])
        self.assertFalse(snap["second_serial_owner"])


if __name__ == "__main__":
    unittest.main()
