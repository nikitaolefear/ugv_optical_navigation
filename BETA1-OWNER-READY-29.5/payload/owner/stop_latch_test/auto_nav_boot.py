"""Cold-boot origin → SRC2 → HOME sequence on the existing local EKF actions.

Does not enable TX, ARM, RELEASE, START, or write alignment_verified.
ACK of SET_EKF_SOURCE_SET is not source-set proof; diagnostics still wait
for a fresh S3SRC1 1 sample after ACK.
"""
from __future__ import annotations

SEQUENCE = ("origin", "src2", "home")
DONE = {
    "origin": "ORIGIN_CONFIRMED",
    "src2": "SRC2_SOURCE_SET_CONFIRMED",
    "home": "HOME_CONFIRMED",
}


class AutoNavBoot:
    def __init__(self, diagnostics, claim_for, guard_for):
        self.diagnostics = diagnostics
        self.claim_for = claim_for
        self.guard_for = guard_for
        self.index = 0
        self.started = False
        self.state = "WAIT_OWNER"
        self.action = None

    def snapshot(self):
        return {
            "state": self.state,
            "action": self.action,
            "index": self.index,
            "setup": getattr(self.diagnostics, "local_ekf_state", None),
            "ack_is_source_proof": False,
            "alignment_written": False,
            "tx_enabled": False,
            "motion_ready": False,
        }

    def tick(self):
        if self.state.startswith("BLOCKED_"):
            return self.state
        if self.index >= len(SEQUENCE):
            self.state = "AUTO_NAV_CONFIRMED"
            self.action = None
            return self.state
        action = SEQUENCE[self.index]
        setup = getattr(self.diagnostics, "local_ekf_state", None)
        if not self.started:
            self.diagnostics.configure_local_ekf(
                action, self.guard_for(action), self.claim_for(action)
            )
            self.started = True
            self.action = action
            self.state = "RUNNING_" + action.upper()
            return self.state
        if setup == DONE[action]:
            self.index += 1
            self.started = False
            if self.index >= len(SEQUENCE):
                self.state = "AUTO_NAV_CONFIRMED"
                self.action = None
            else:
                self.state = "WAIT_" + SEQUENCE[self.index].upper()
            return self.state
        if isinstance(setup, str) and setup.startswith("BLOCKED_"):
            self.state = setup
            return self.state
        self.state = "RUNNING_" + action.upper()
        return self.state
