#!/usr/bin/env python3
from pathlib import Path
import shutil

src = Path("/var/lib/ugv-day43-service-mode/upgrade-76d076be705540638cb705316bad0062/upload.lua")
dst = Path("/tmp/ugv_brake_mt_release.lua")
shutil.copyfile(src, dst)
t = dst.read_text(encoding="utf-8")
old = """        if stop_seen then
            clear_mt_permit()
            request_cutoff()
            hold_throttle()
        elseif (not apply) and mt_ms then
            -- Timed SERVICE motor-test window: do not fight DO_MOTOR_TEST with
            -- hold_throttle OR arming:disarm() (Rover 4.7.2 rejects/zeros MT while
            -- continuous DISARM is asserted). STOP/cutoff still clears permit below.
            -- Window is absolute ≤ MT_MAX_MS from this packet. No auto-rearm/retry.
            local win = mt_ms
            if win > MT_MAX_MS then win = MT_MAX_MS end
            mt_deadline = now + win
            -- Leave throttle alone for the timed window (no hold_throttle / no disarm).
        elseif (not apply) and mt_permit_active(now) then
            -- Active permit remainder: still no disarm/hold_throttle until timeout.
        else
            -- Default fail-closed traction (same as pre-SERVICE-MODE WEB MANUAL).
            clear_mt_permit()
            request_cutoff()
            hold_throttle()
        end"""
new = """        if stop_seen then
            clear_mt_permit()
            request_cutoff()
            hold_throttle()
        elseif (not apply) and mt_ms then
            -- Timed SERVICE motor-test window: do not fight DO_MOTOR_TEST with
            -- hold_throttle OR arming:disarm() (Rover 4.7.2 rejects/zeros MT while
            -- continuous DISARM is asserted). STOP/cutoff still clears permit below.
            -- Window is absolute ≤ MT_MAX_MS from this packet. No auto-rearm/retry.
            local win = mt_ms
            if win > MT_MAX_MS then win = MT_MAX_MS end
            mt_deadline = now + win
            pcall(function()
                gcs:send_text(6, string.format("UGVB_MT_RX %u", win))
            end)
            -- Leave throttle alone for the timed window (no hold_throttle / no disarm).
        elseif (not apply) and mt_permit_active(now) then
            -- Active permit remainder: still no disarm/hold_throttle until timeout.
        elseif not apply then
            -- WEB MANUAL RELEASE held: do not assert continuous DISARM/hold_throttle.
            -- Allows DO_MOTOR_TEST while brakes are released. STOP still cutoffs above.
            -- APPLY path below remains fail-closed.
            if mt_ms then
                local win = mt_ms
                if win > MT_MAX_MS then win = MT_MAX_MS end
                mt_deadline = now + win
            end
        else
            -- Default fail-closed traction (same as pre-SERVICE-MODE WEB MANUAL).
            clear_mt_permit()
            request_cutoff()
            hold_throttle()
        end"""
if old not in t:
    raise SystemExit("pattern missing")
dst.write_text(t.replace(old, new, 1), encoding="utf-8")
print("LUA_PATCHED", dst, "size", dst.stat().st_size)
