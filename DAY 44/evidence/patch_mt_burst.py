#!/usr/bin/env python3
from pathlib import Path

svc = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/service_mode.py")
text = svc.read_text(encoding="utf-8")
old = """                packet = mav.MAVLink_named_value_int_message(
                    int(now * 1000) & 0xFFFFFFFF, MT_WIRE, remain_ms
                ).pack(encoder)
                if os.get_blocking(fd):
                    raise OSError("owner fd must be nonblocking")
                if os.write(fd, packet) != len(packet):
                    raise OSError("partial UGVSRVMT1 write")
                encoder.seq = (encoder.seq + 1) % 256
                return {"mt_tx": True, "remain_ms": remain_ms, "motor": self.mt_motor}"""
new = """                packet = mav.MAVLink_named_value_int_message(
                    int(now * 1000) & 0xFFFFFFFF, MT_WIRE, remain_ms
                ).pack(encoder)
                if os.get_blocking(fd):
                    raise OSError("owner fd must be nonblocking")
                # Burst so Lua depth-4 RX still observes UGVSRVMT01 amid KEEP traffic.
                wrote = 0
                for _ in range(3):
                    n = os.write(fd, packet)
                    if n != len(packet):
                        raise OSError("partial UGVSRVMT1 write")
                    wrote += 1
                    encoder.seq = (encoder.seq + 1) % 256
                return {"mt_tx": True, "remain_ms": remain_ms, "motor": self.mt_motor, "burst": wrote}"""
if old not in text:
    raise SystemExit("service_mode pattern not found")
if "burst so Lua depth-4" in text.lower() or '"burst": wrote' in text:
    print("service_mode already patched")
else:
    svc.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("PATCHED service_mode")

hr = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
text = hr.read_text(encoding="utf-8")
if "Re-assert MT permit after KEEP flood" in text:
    print("hold_runner already patched")
elif "_svc.tick_release_keep()" in text and "Re-assert MT permit after KEEP flood" not in text:
    # Insert re-assert after first KEEP + prev tick block, tolerant of _rx signature.
    needle = "            if _prev is not None:\n                _prev(fd)\n"
    # Prefer the service_bench_tick occurrence that follows tick_release_keep.
    idx = text.find("_svc.tick_release_keep()")
    if idx < 0:
        raise SystemExit("hold_runner KEEP marker not found")
    pos = text.find(needle, idx)
    if pos < 0:
        raise SystemExit("hold_runner prev(fd) marker not found")
    insert = (
        needle
        + "            # Re-assert MT permit after KEEP flood.\n"
        + "            _svc.tick(fd, encoder)\n"
    )
    text = text[:pos] + insert + text[pos + len(needle) :]
    hr.write_text(text, encoding="utf-8")
    print("PATCHED hold_runner")
else:
    raise SystemExit("hold_runner unexpected state")
