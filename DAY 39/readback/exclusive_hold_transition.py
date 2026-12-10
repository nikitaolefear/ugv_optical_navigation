"""One admitted MANUAL-to-HOLD request through the DAY39 exclusive Owner window."""
import argparse
import os
from pathlib import Path
import select
import signal
import time

import exclusive_readback as shared
from hold_observer import load_recorder

MANUAL = 0
HOLD = 4
ATTEMPT = Path(__file__).with_name("hold-transition.attempt")


def wait_mode(mav, fd, deadline, *, before):
    parser = mav.MAVLink(None)
    parser.robust_parsing = True
    while (remaining := deadline - time.monotonic()) > 0:
        if not select.select([fd], [], [], remaining)[0]:
            break
        data = os.read(fd, 4096)
        if not data:
            raise OSError("Serial EOF")
        for heartbeat in parser.parse_buffer(data) or ():
            if heartbeat.get_type() != "HEARTBEAT":
                continue
            if (heartbeat.get_srcSystem(), heartbeat.get_srcComponent()) != (1, 1):
                continue
            if (heartbeat.autopilot != mav.MAV_AUTOPILOT_ARDUPILOTMEGA
                or heartbeat.type != mav.MAV_TYPE_GROUND_ROVER
                or heartbeat.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED):
                raise RuntimeError("Expected a DISARMED ArduPilot Rover heartbeat from 1/1")
            if before and heartbeat.custom_mode != MANUAL:
                raise RuntimeError("Fresh MANUAL heartbeat required before sending")
            if not before and heartbeat.custom_mode not in (MANUAL, HOLD):
                raise RuntimeError("Unexpected FC mode while waiting for HOLD")
            if before or heartbeat.custom_mode == HOLD:
                return
    raise TimeoutError("No qualifying fresh MANUAL/HOLD heartbeat")


def send_once(mav, fd, recorder, first, identity):
    import termios

    # Packet construction follows the historical hold_sender. SET_MODE addresses a system only.
    encoder = mav.MAVLink(None, srcSystem=255, srcComponent=190)
    frame = mav.MAVLink_set_mode_message(
        1, mav.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, HOLD).pack(encoder)
    termios.tcflush(fd, termios.TCIFLUSH)
    wait_mode(mav, fd, time.monotonic() + 4, before=True)
    # Revalidate protection after Owner-down, then obtain another fresh heartbeat near the write.
    if (not recorder.inhibit_trusted() or shared.unit()[2] != 0
        or shared.ownership([os.getpid()]) != identity):
        raise RuntimeError("Inhibit or exclusive Owner-down window lost")
    journal = recorder.kernel_journal(first["pi_boot_id"], first["journal_cursor"])
    if not journal["covered"] or journal["events"]:
        raise RuntimeError("Kernel journal coverage or USB safety lost")
    termios.tcflush(fd, termios.TCIFLUSH)
    wait_mode(mav, fd, time.monotonic() + 2, before=True)
    with ATTEMPT.open("x", encoding="ascii") as marker:
        marker.write("SET_MODE_MAY_HAVE_BEEN_SENT\n")
        marker.flush()
        os.fsync(marker.fileno())
    deadline = time.monotonic() + 1
    if not select.select([], [fd], [], max(0., deadline - time.monotonic()))[1]:
        raise TimeoutError("Serial write not ready; no retry in this staging directory")
    if not recorder.inhibit_trusted():
        raise RuntimeError("Trusted inhibit lost before write")
    termios.tcflush(fd, termios.TCIFLUSH)
    print("SET_MODE_WRITE_ATTEMPT target=1 mode=4", flush=True)
    if os.write(fd, frame) != len(frame):
        raise OSError("Short or uncertain SET_MODE write; no retry")
    wait_mode(mav, fd, time.monotonic() + 5, before=False)
    print("HOLD_HEARTBEAT_CONFIRMED source=1/1 DISARMED", flush=True)


def transition(recorder, mav):
    shared.trusted_socket_helper()
    shared.socket_identity(shared.SOCKET)
    if ATTEMPT.exists() or ATTEMPT.is_symlink():
        raise RuntimeError("This staging directory already contains a transition attempt")
    before = shared.prove_active()
    if {b"--enable-bench-hold", b"--externalnav-tx", b"--ch6-mode-change",
        b"--navigation-hold-watchdog", b"--dynamic-mission-profile"} & set(before[3]):
        raise RuntimeError("Unexpected active Owner control flags")
    first = shared.guarded_sample(recorder)
    if first["owner_pid"] != before[0]:
        raise RuntimeError("Owner changed before stop")
    confirmed = False
    try:
        shared.run("systemctl", "stop", shared.UNIT, seconds=35)
        with shared.exclusive_port(before[2]) as fd:
            send_once(mav, fd, recorder, first, before[2])
        confirmed = True
    finally:
        for name in shared.SIGNALS:
            signal.signal(getattr(signal, name), signal.SIG_IGN)
        restored = shared.restore(recorder)
        print("OWNER_RESTORED", restored[0], flush=True)
        if restored[2:] != before[2:]:
            raise RuntimeError("Restored serial identity or Owner profile changed")
        modes = (HOLD,) if confirmed else (MANUAL, HOLD)
        shared.observe_60(recorder, restored, first, modes=modes)
        print("POST_RESTORE_60S_PASS", flush=True)
    if confirmed:
        print("HOLD_TRANSITION_PASS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("transition", "restore-only"))
    parser.add_argument("--owner-down-admitted", action="store_true",
                        help="Operator confirms isolation, both brakes APPLY, STOP and fresh readback")
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Operator sudo is required")
    if args.action == "transition" and not args.owner_down_admitted:
        parser.error("Separate Owner-down admission is required")
    recorder, _ = load_recorder(Path(__file__).with_name("record_hold_stability.py"))
    with shared.session_lock():
        if args.action == "transition":
            from pymavlink.dialects.v20 import ardupilotmega
            transition(recorder, ardupilotmega)
        else:
            restored = shared.restore(recorder)
            shared.observe_60(recorder, restored, modes=(MANUAL, HOLD))
            print("RESTORE_ONLY_60S_PASS", flush=True)


if __name__ == "__main__":
    main()
