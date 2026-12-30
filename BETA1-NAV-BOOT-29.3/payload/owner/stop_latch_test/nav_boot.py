"""Cold-boot navigation readiness for the existing Owner.

Does not open serial, enable TX, ARM, RELEASE, START, or write Pixhawk
parameters. Does not set alignment_verified. Motion locks stay in Owner.
"""
from __future__ import annotations

from stop_latch_test.ekf_source_set import (
    home_matches_origin,
    latest_source_sample,
    optical_aiding,
    origin_raw_ok,
    selected_src2,
    source_fresh,
)

SRC2_PARAMS = {
    'AHRS_EKF_TYPE': 3,
    'EK3_ENABLE': 1,
    'EK3_SRC2_POSXY': 6,
    'EK3_SRC2_YAW': 6,
}


def _param(params, name):
    row = params.get(name) if isinstance(params, dict) else None
    if isinstance(row, dict):
        return row.get('value')
    return row


def src2_params_ready(params):
    return all(_param(params, name) == value for name, value in SRC2_PARAMS.items())


def alignment_gate(alignment):
    alignment = alignment if isinstance(alignment, dict) else {}
    verified = alignment.get('alignment_verified') is True
    reason = alignment.get('reason')
    if verified:
        return {'ready': True, 'reason': reason or 'VERIFIED', 'cold_boot_required': False}
    if reason == 'RECORD_BOOT_MISMATCH':
        return {
            'ready': False,
            'reason': 'RECORD_BOOT_MISMATCH',
            'cold_boot_required': True,
            'alignment_verified': False,
        }
    return {
        'ready': False,
        'reason': reason or 'ALIGNMENT_UNVERIFIED',
        'cold_boot_required': False,
        'alignment_verified': False,
    }


def evaluate_nav_boot(*, diagnostics=None, nav=None, alignment=None, boot_id=None, now=None):
    diagnostics = diagnostics if isinstance(diagnostics, dict) else {}
    nav = nav if isinstance(nav, dict) else {}
    params = diagnostics.get('parameters') or {}
    origin = diagnostics.get('ekf_origin')
    home = diagnostics.get('home_position')
    sample = latest_source_sample(diagnostics.get('statustext'))
    setup = diagnostics.get('local_ekf_setup')
    align = alignment_gate(alignment)
    origin_ok = origin_raw_ok(origin)
    home_ok = home_matches_origin(home, origin if isinstance(origin, dict) else {})
    src2_selected = selected_src2(sample, now=now)
    aiding = optical_aiding(
        nav,
        ekf_flags=((diagnostics.get('ekf_status') or {}) if isinstance(diagnostics.get('ekf_status'), dict) else {}).get('flags'),
        local_position=diagnostics.get('local_position_ned'),
    )
    pose_ok = nav.get('pose_fresh') is True and nav.get('marker') == 24
    gates = {
        'origin_confirmed': origin_ok,
        'src2_params_ready': src2_params_ready(params),
        'src2_selected': src2_selected,
        'src2_label_fresh': source_fresh(sample, now=now),
        'alignment_ready': align['ready'],
        'home_confirmed': home_ok,
        'optical_pose_id24': pose_ok,
        'optical_aiding': aiding,
        'tx_enabled': nav.get('tx_enabled') is True,
    }
    blockers = [name for name, ready in (
        ('ORIGIN', origin_ok),
        ('SRC2_PARAMS', gates['src2_params_ready']),
        ('SRC2_SELECTED', src2_selected),
        ('ALIGNMENT', align['ready']),
        ('HOME', home_ok),
    ) if not ready]
    # Source-set selection does not wait for ExternalNav TX or alignment.
    # Alignment does not become true from a boot mismatch or a fresh pose.
    # Optical aiding is a later gate and is not required to confirm SRC2.
    stage = 'READY' if not blockers and aiding else (
        'WAIT_OPTICAL_AIDING' if not blockers else 'WAIT_' + blockers[0]
    )
    if align.get('cold_boot_required'):
        stage = 'WAIT_ALIGNMENT_COLD_BOOT' if origin_ok and src2_selected else stage
    return {
        'boot_id': boot_id,
        'stage': stage,
        'gates': gates,
        'blockers': blockers,
        'origin': origin,
        'home': home,
        'source': sample,
        'local_ekf_setup': setup,
        'alignment': align,
        'nav': {
            'tx_enabled': nav.get('tx_enabled'),
            'sent': nav.get('sent'),
            'pose_fresh': nav.get('pose_fresh'),
            'marker': nav.get('marker'),
            'alignment_verified': nav.get('alignment_verified'),
        },
        'ack_is_source_proof': False,
        's3src_prefix_is_set_proof': False,
        'optical_pose_is_aiding_proof': False,
        'motion_ready': False,
    }
