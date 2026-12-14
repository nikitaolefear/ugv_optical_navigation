from pathlib import Path
hr = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py").read_text(errors="ignore")
for msg in [
    "Brake HOLD-only requires the functional owner and passive observations",
    "PWM observation requires the sole owner in a dedicated diagnostic profile",
    "Isolated brake cycle requires HOLD-only without mission or navigation writes",
]:
    idx = hr.find(msg)
    print("====", msg)
    print(hr[max(0, idx - 450) : idx + 120])
    print()
