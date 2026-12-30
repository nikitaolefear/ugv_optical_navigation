"""Standard automatic CAN forwarding admission for the existing CanForwardGate.

Does not send CAN_FORWARD, skip the marker check, or bypass HOLD / DISARMED /
STOP latch / inhibit. The gate still requires the boot marker file.
"""
from __future__ import annotations

import os
from pathlib import Path

CAN_FORWARD_MARKER = "/run/ugv-day43-vesc-rtdata/can-forward-admitted"


def admit_standard_marker(*, hold, disarmed, stop_latch, inhibit, marker=CAN_FORWARD_MARKER) -> bool:
    """Create the standard boot marker only while the protected hold gates are true.

    CanForwardGate.admitted() remains os.path.isfile(marker). This helper never
    enables forwarding by itself.
    """
    if not (hold and disarmed and stop_latch and inhibit):
        return os.path.isfile(marker)
    path = Path(marker)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file():
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            fd = os.open(str(path), flags, 0o640)
            os.close(fd)
        return path.is_file()
    except OSError:
        return os.path.isfile(marker)
