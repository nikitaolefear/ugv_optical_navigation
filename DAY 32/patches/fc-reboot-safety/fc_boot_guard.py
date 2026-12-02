#!/usr/bin/env python3
"""Detect FC uptime regression while Owner PID may stay unchanged.

Minimal offline helper for Owner telemetry: when HEARTBEAT/SYSTEM_TIME
time_boot_ms decreases, treat it as a Pixhawk reboot even if USB did not
drop long enough to trip the heartbeat-gap path.

Intended integration (NOT installed by this package):
  on each accepted autopilot HEARTBEAT (and optional SYSTEM_TIME):
      if note_boot_ms(state, msg.time_boot_ms):
          heartbeat_safety_serial += 1
          optionally call owner_lost() / clear message cache

Does not SET_MODE, RELEASE, ARM, or enable ExternalNav TX.
"""
from __future__ import annotations


def note_boot_ms(state: dict, boot_ms) -> bool:
    """Update state['last_fc_boot_ms']. Return True if a reboot was detected.

    state is a mutable dict owned by the telemetry reader.
    """
    if type(boot_ms) not in (int, float) or boot_ms < 0:
        return False
    boot_ms = int(boot_ms)
    previous = state.get('last_fc_boot_ms')
    state['last_fc_boot_ms'] = boot_ms
    if previous is None:
        return False
    return boot_ms < previous


def safety_actions_on_reboot(*, call_owner_lost: bool = True) -> dict:
    """Describe required Owner reactions (for docs/tests; no I/O)."""
    return {
        'bump_heartbeat_safety_serial': True,
        'call_owner_lost': bool(call_owner_lost),
        'clear_stale_messages': True,
        'auto_release': False,
        'auto_set_mode_hold': False,
        'auto_enable_tx': False,
        'auto_resume_mission': False,
    }
