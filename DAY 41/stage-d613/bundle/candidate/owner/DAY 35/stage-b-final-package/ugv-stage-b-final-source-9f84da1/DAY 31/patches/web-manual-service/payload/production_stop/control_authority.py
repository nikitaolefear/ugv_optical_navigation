"""Exclusive command authority for DAY 31. Policy only: no PWM, ARM, or traction.

ELRS loss is a safe stop only while RC is the selected authority.
Selecting an authority never releases the brakes.
"""

AUTHORITIES = ('WEB_MANUAL', 'RC', 'AUTO', 'DIAGNOSTIC_WEB')

# Reviewed evidence required before anyone may call the Pi-independent RC path verified.
# Absence of any item stays UNVERIFIED. This module never supplies the evidence.
PI_INDEPENDENCE_FLAGS = (
    'receiver_wired_to_pixhawk_rcin',
    'raspberry_pi_not_in_command_path',
    'ch3_traction_without_pi',
    'ch8_brakes_without_pi',
    'rc_failsafe_applies_without_pi',
    'no_web_wifi_required',
)

_GO_BLOCKS = frozenset({None, 'BRAKE_TEST_GO_CLOSED', 'BRAKE_TEST_PHASE_INVALID'})


def _known(authority):
    if authority not in AUTHORITIES:
        raise ValueError('unknown authority')
    return authority


def elrs_loss_effect(authority):
    """What an ELRS loss does while this authority is selected."""
    _known(authority)
    if authority == 'RC':
        return 'SAFE_STOP'
    return 'IGNORE'


def source_loss_effect(authority):
    """Loss of the selected command source. Never a switch to another source."""
    _known(authority)
    return 'SAFE_STOP'


def auto_failsafe_causes():
    """AUTO stops on its own contract. ELRS is not one of the causes."""
    return ('OWNER_LOST', 'NAV_INTEGRITY_LOST', 'ADMISSION_LOST')


def _safe_gates(*, explicit, disarmed, brakes_applied, release_active, motion):
    if not explicit:
        return 'AUTHORITY_SWITCH_NOT_EXPLICIT'
    if not disarmed:
        return 'AUTHORITY_SWITCH_ARMED'
    if release_active or not brakes_applied:
        return 'AUTHORITY_SWITCH_NOT_APPLIED'
    if motion:
        return 'AUTHORITY_SWITCH_MOTION'
    return None


def switch_authority(*, current, target, explicit, disarmed, brakes_applied,
                     release_active, motion):
    if target not in AUTHORITIES:
        return False, 'AUTHORITY_TARGET_INVALID'
    if current == target:
        return False, 'AUTHORITY_UNCHANGED'
    reason = _safe_gates(explicit=explicit, disarmed=disarmed, brakes_applied=brakes_applied,
                         release_active=release_active, motion=motion)
    if reason:
        return False, reason
    return True, None


class AuthorityLatch:
    """One active source. Restoration does not switch and does not release."""

    def __init__(self):
        self.current = None
        self.release_permitted = False

    def engage(self, target, *, explicit, disarmed, brakes_applied, release_active, motion):
        if target not in AUTHORITIES:
            return False, 'AUTHORITY_TARGET_INVALID'
        reason = _safe_gates(explicit=explicit, disarmed=disarmed, brakes_applied=brakes_applied,
                             release_active=release_active, motion=motion)
        if reason:
            return False, reason
        if self.current == target:
            return False, 'AUTHORITY_UNCHANGED'
        self.current = target
        self.release_permitted = False
        return True, None

    def accepts_release(self, source):
        return (self.release_permitted and source == self.current
                and source in ('WEB_MANUAL', 'RC', 'DIAGNOSTIC_WEB'))

    def note_explicit_release(self, source):
        """Record an operator request. Does not command PWM."""
        if source != self.current or source not in ('WEB_MANUAL', 'RC', 'DIAGNOSTIC_WEB'):
            return False
        self.release_permitted = True
        return True

    def accepts_motion(self, source):
        # This patch does not command traction from any source.
        # WEB manual reposition is unpowered. RC-without-Pi is still unverified.
        del source
        return False

    def on_source_lost(self):
        self.release_permitted = False

    def on_link_restored(self):
        """Link return keeps the same source and does not permit RELEASE."""
        return self.current, self.release_permitted


def manual_release_gate(*, manual, diagnostic_armed, go_blocker, link_blocker):
    """RELEASE gate only. APPLY and STOP must not call this.

    Diagnostic WEB keeps the DAY 30 GO blocker.
    WEB manual ignores GO when no diagnostic is armed, and stays blocked while one is.
    """
    if not manual:
        return go_blocker or link_blocker
    if diagnostic_armed or go_blocker is not None:
        if go_blocker not in _GO_BLOCKS:
            return go_blocker
        return 'BRAKE_DIAGNOSTIC_ARMED'
    return link_blocker


def pi_independence_status(evidence):
    """RC independence from the Raspberry Pi. Default is UNVERIFIED."""
    if not isinstance(evidence, dict):
        return 'UNVERIFIED', ['EVIDENCE_ABSENT']
    missing = [name for name in PI_INDEPENDENCE_FLAGS if evidence.get(name) is not True]
    reviewer = evidence.get('reviewed_by')
    if not isinstance(reviewer, str) or not reviewer.strip():
        missing.append('reviewed_by')
    if missing:
        return 'UNVERIFIED', missing
    return 'VERIFIED', []


def web_elrs_coexistence(*, service, servo5_function, servo6_function, rc_options, wire_name):
    """Static check: ELRS receiver back on Pixhawk RCIN while WEB manual owns the brakes.

    Possible means the brake outputs are Lua-owned and CH8 is not the wire.
    It is not a physical test and does not change FS_* or RC_OPTIONS.
    """
    reasons = []
    if service != 3:
        reasons.append('UGVB_SERVICE_NOT_WEB_MANUAL')
    if servo5_function != 94 or servo6_function != 95:
        reasons.append('BRAKE_OUTPUT_NOT_EXCLUSIVE_LUA')
    if not isinstance(rc_options, int) or (rc_options & 2) == 0:
        reasons.append('MAVLINK_RC_OVERRIDE_NOT_BANNED')
    if wire_name not in (b'UGVWEBMAN1', 'UGVWEBMAN1'):
        reasons.append('WIRE_NOT_WEB_MANUAL')
    return (not reasons), reasons
