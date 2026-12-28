#!/usr/bin/env python3
"""Start the physical Owner read-only adapter against loopback HTTP only."""
from __future__ import annotations

import os
import signal
import threading

from .adapter import DEFAULT_ENDPOINTS, BackendClient, ReadOnlyAdapter
from .http_reader import LoopbackReader


def endpoints_from_env():
    return {
        "telemetry": os.environ.get("UGV_BETA1_OWNER_TELEMETRY_URL", DEFAULT_ENDPOINTS["telemetry"]),
        "production_stop": os.environ.get("UGV_BETA1_OWNER_STOP_URL", DEFAULT_ENDPOINTS["production_stop"]),
        "diagnostics": os.environ.get("UGV_BETA1_OWNER_DIAG_URL", DEFAULT_ENDPOINTS["diagnostics"]),
        "externalnav": os.environ.get("UGV_BETA1_OWNER_NAV_URL", DEFAULT_ENDPOINTS["externalnav"]),
    }


def main():
    if os.environ.get("UGV_BETA1_TRANSPORT", "").strip().upper() != "LIVE_READONLY":
        raise SystemExit("REFUSE_TRANSPORT: adapter starts only for LIVE_READONLY")
    if os.environ.get("UGV_BETA1_LIVE", "").strip() in {"1", "true", "TRUE", "yes"}:
        raise SystemExit("REFUSE_LIVE")
    token = os.environ.get("BETA_SIMULATOR", "")
    if len(token) < 16:
        raise SystemExit("TOKENS_MISSING BETA_SIMULATOR")
    reader = LoopbackReader(endpoints_from_env(), cookie=os.environ.get("UGV_BETA1_HMI_COOKIE"))
    backend = BackendClient(
        os.environ.get("BETA1_BACKEND_URL", "http://127.0.0.1:5051/api/beta1"),
        token,
    )
    adapter = ReadOnlyAdapter(reader, backend)
    stop = threading.Event()

    def terminate(_signum, _frame):
        stop.set()

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    adapter.run(period_s=0.1, stop=stop)


if __name__ == "__main__":
    main()
