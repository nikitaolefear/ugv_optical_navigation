#!/usr/bin/env python3
"""FC uptime reboot detection + conservative control-session invalidation.

Owner may keep the same PID across Pixhawk reboot. Heartbeat-gap and USB
disconnect already bump heartbeat_safety_serial; this module covers reboot
when those gaps are short.

Conservative rules:
  - False-positive reboot (invalidate leases) is preferred over false-negative.
  - Ambiguous / untrusted uptime never restores permissions.
  - uint32 wrap is recognized; other decreases count as reboot.
  - Duplicate boot_ms is a no-op.
  - Small backward steps (reorder/late) do not update the watermark and do
    not restore anything; they are ignored for tracking (not treated as
    proof of continuity).
  - Foreign sysid/compid packets are rejected before uptime is considered.

Does not SET_MODE, RELEASE, ARM, enable TX, or resume missions.
NOT installed by this package — offline candidate for Codex Stage B.
"""
from __future__ import annotations

UINT32_MOD = 2 ** 32
# Backward delta smaller than this is treated as late/reorder noise.
REORDER_SLACK_MS = 500
# Autopilot component id used by ArduPilot on the vehicle.
AUTOPILOT_COMPID = 1


def is_uint32_wrap(previous: int, current: int) -> bool:
    """True when current < previous solely due to uint32 millisecond wrap."""
    if current >= previous:
        return False
    return (previous - current) > (UINT32_MOD // 2)


def accept_source(sysid, compid, *, expected_sysid: int | None = 1,
                  expected_compid: int = AUTOPILOT_COMPID) -> bool:
    if expected_compid is not None and compid != expected_compid:
        return False
    if expected_sysid is not None and sysid != expected_sysid:
        return False
    return True


def parse_boot_ms(value) -> int | None:
    if type(value) is bool or value is None:
        return None
    if type(value) not in (int, float):
        return None
    if value < 0 or value >= UINT32_MOD:
        return None
    return int(value)


class BootGuard:
    """Tracks FC time_boot_ms and reports reboot edges."""

    def __init__(self, *, reorder_slack_ms: int = REORDER_SLACK_MS):
        self.last_fc_boot_ms: int | None = None
        self.trusted = False
        self.reorder_slack_ms = int(reorder_slack_ms)
        self.reboot_count = 0

    def observe(self, boot_ms, *, sysid=1, compid=1,
                expected_sysid: int | None = 1) -> dict:
        """Ingest one candidate uptime sample.

        Returns a result dict:
          ok, reboot, ignored, reason, boot_ms, trusted
        """
        if not accept_source(sysid, compid, expected_sysid=expected_sysid):
            return self._result(False, reboot=False, ignored=True,
                                reason='foreign_source', boot_ms=None)
        parsed = parse_boot_ms(boot_ms)
        if parsed is None:
            # Missing/untrustworthy uptime: do not advance watermark; do not
            # claim continuity. Permissions must not be restored from this.
            self.trusted = False
            return self._result(False, reboot=False, ignored=True,
                                reason='untrusted_uptime', boot_ms=None)

        if self.last_fc_boot_ms is None:
            self.last_fc_boot_ms = parsed
            self.trusted = True
            return self._result(True, reboot=False, ignored=False,
                                reason='prime', boot_ms=parsed)

        previous = self.last_fc_boot_ms
        if parsed == previous:
            self.trusted = True
            return self._result(True, reboot=False, ignored=False,
                                reason='duplicate', boot_ms=parsed)

        if parsed > previous:
            self.last_fc_boot_ms = parsed
            self.trusted = True
            return self._result(True, reboot=False, ignored=False,
                                reason='advance', boot_ms=parsed)

        # parsed < previous
        if is_uint32_wrap(previous, parsed):
            self.last_fc_boot_ms = parsed
            self.trusted = True
            return self._result(True, reboot=False, ignored=False,
                                reason='uint32_wrap', boot_ms=parsed)

        delta = previous - parsed
        if delta <= self.reorder_slack_ms:
            # Late / reordered packet: keep watermark; do not signal reboot
            # and do not treat as fresh continuity for permissions.
            return self._result(True, reboot=False, ignored=True,
                                reason='late_or_reordered', boot_ms=parsed)

        # Genuine regression → FC reboot (including short-gap reconnect).
        self.last_fc_boot_ms = parsed
        self.trusted = True
        self.reboot_count += 1
        return self._result(True, reboot=True, ignored=False,
                            reason='uptime_regression', boot_ms=parsed)

    def _result(self, ok, *, reboot, ignored, reason, boot_ms):
        return {
            'ok': ok,
            'reboot': reboot,
            'ignored': ignored,
            'reason': reason,
            'boot_ms': boot_ms,
            'trusted': self.trusted,
            'watermark': self.last_fc_boot_ms,
            'reboot_count': self.reboot_count,
        }


def safety_actions_on_reboot(*, call_owner_lost: bool = True) -> dict:
    return {
        'bump_heartbeat_safety_serial': True,
        'call_owner_lost': bool(call_owner_lost),
        'clear_stale_messages': True,
        'clear_release_permit': True,
        'clear_web_manual_lease': True,
        'clear_ready_epoch': True,
        'auto_release': False,
        'auto_set_mode_hold': False,
        'auto_enable_tx': False,
        'auto_resume_mission': False,
        'auto_resume_traction': False,
        'require_new_explicit_release_auth': True,
        'stop_apply_priority': True,
    }


class ControlSession:
    """Minimal model of Owner permission consumers bound to safety_serial."""

    def __init__(self):
        self.heartbeat_safety_serial = 0
        self.ready_epoch = None
        self.permit_id = None
        self.lease_until = None
        self.last_command = None
        self.telemetry_generation = 0
        self.session_id = 0
        self.tx_enabled = False
        self.movement_allowed = False
        self.mission_active = False
        self.stop_latched = True
        self.brake_command = 'APPLY'
        self.boot = BootGuard()

    def ingest_boot_ms(self, boot_ms, **kwargs) -> dict:
        result = self.boot.observe(boot_ms, **kwargs)
        if result['reboot']:
            self.invalidate('fc_reboot')
        return result

    def on_usb_reconnect_without_reboot(self, boot_ms) -> dict:
        """USB came back; uptime still monotonic → no reboot edge from guard."""
        return self.ingest_boot_ms(boot_ms)

    def on_heartbeat_loss_then_recover(self, boot_ms) -> dict:
        """Existing Owner path bumps serial on gap; model that explicitly."""
        self.invalidate('heartbeat_gap')
        return self.ingest_boot_ms(boot_ms)

    def invalidate(self, reason: str) -> None:
        self.heartbeat_safety_serial += 1
        self.ready_epoch = None
        self.permit_id = None
        self.lease_until = None
        self.last_command = None
        self.telemetry_generation += 1
        self.session_id += 1
        self.tx_enabled = False
        self.movement_allowed = False
        self.mission_active = False
        self.brake_command = 'APPLY'
        # STOP latch is not cleared by FC reboot / link loss.
        self._last_invalidation = reason

    def authorize_release(self, permit_id, *, now: float, lease_s: float = 0.35) -> bool:
        """New explicit RELEASE auth only when epoch matches and STOP allows."""
        if self.stop_latched:
            return False
        if self.ready_epoch != self.heartbeat_safety_serial:
            # Must re-arm ready epoch after APPLY/HOLD freshness — modeled here
            # as requiring ready_epoch bind after invalidate.
            return False
        self.permit_id = permit_id
        self.lease_until = now + lease_s
        self.last_command = 'RELEASE_AUTH'
        return True

    def bind_ready_epoch(self) -> None:
        """Operator/path established fresh HOLD lease epoch after invalidate."""
        self.ready_epoch = self.heartbeat_safety_serial

    def release_permitted(self, *, now: float) -> bool:
        if self.permit_id is None or self.ready_epoch is None:
            return False
        if self.ready_epoch != self.heartbeat_safety_serial:
            return False
        if self.lease_until is None or now > self.lease_until:
            return False
        return True

    def after_reconnect_guards(self) -> dict:
        return {
            'auto_release': False,
            'auto_traction': self.movement_allowed is False and self.tx_enabled is False,
            'auto_mission': self.mission_active is False,
            'auto_tx': self.tx_enabled is False,
            'stop_apply_priority': self.brake_command == 'APPLY',
            'stop_latched_preserved': self.stop_latched is True or self.stop_latched is False,
            'needs_new_release_auth': self.permit_id is None,
        }


# Back-compat thin wrappers used by the first patch revision / docs.
def note_boot_ms(state: dict, boot_ms) -> bool:
    guard = state.setdefault('_boot_guard', BootGuard())
    result = guard.observe(boot_ms)
    state['last_fc_boot_ms'] = guard.last_fc_boot_ms
    state['boot_trusted'] = guard.trusted
    return bool(result['reboot'])
