-- Functional brake arbitration plus STOP traction cutoff plus Owner traction consumer.
-- DAY43 service-3 compatible autoload: single /APM/scripts/ugv_brake.lua.
-- Adds UGVB_SERVICE=3 / UGVWEBMAN1 WEB MANUAL (self-contained; no modules require).
-- STOP cutoff forces HOLD (mode 4) and DISARM and blocks traction. It does not ARM.
-- Default path: missing Owner authority is CUTOFF. Active UGVSTOPC1=1 always cuts.
-- Short confirmed traction permit UGVTRPRM01 (1..5000 ms) may clear the latch during
-- an admitted motion session. It never overrides an active STOP command.
-- SERVICE MODE still adds timed motor-test permit wire UGVSRVMT01 (1..5000 ms).
-- UGVSTOPC1 / STOP always clears UGVSRVMT01 and UGVTRPRM01 immediately (no auto-resume).
-- WEB MANUAL may RELEASE brakes while DISARMED; mission traction needs permit + GUIDED.
-- Persist never auto-resumes motion. No second autoload script.
local HOLD, KEEP, RESET_RELEASE = 0, 1, 2
local period, lease = 50, 350
local STOP_HOLD_MODE = 4
local GUIDED_MODE = 15
local STOP_WIRE = "UGVSTOPC1"
local STOP_CUTOFF = 1
local TRACTION_WIRE = "UGVTRACTN1"
local PERMIT_WIRE = "UGVTRPRM01"
local START_WIRE = "UGVTRST001"
local MT_WIRE = "UGVSRVMT01"
local MT_MAX_MS = 5000
local PERMIT_MAX_MS = 5000
-- Experimental command ceiling for DAY44 hung/outing. VESC firmware unchanged.
local DUTY_LIMIT = 0.15
local DUTY_SCALE = 10000
local MAX_MILLI = 1500
local APPLY_PWM = 999
local cutoff_last_at
local cutoff_latched = true
local last_milli, last_at
local mt_deadline
local permit_deadline, permit_session, last_start_session
local owner_seen_at
-- Absolute WEB-direct RELEASE window (ms). Lease stays 350; CH8 service has no web_started.
local web_window = 15000
local KEY = 87
assert(param:add_table(KEY, "UGVB_", 10), "UGV brake parameter table")
local names = {"LINK", "CH_APPLY", "CH_RELEASE", "L_APPLY", "L_RELEASE", "R_APPLY", "R_RELEASE", "STEP"}
for i, name in ipairs(names) do
    assert(param:add_param(KEY, i, name, -1), "UGV brake parameter")
end
assert(param:add_param(KEY, 9, "APPLY_ONLY", 0), "UGV bench APPLY-only parameter")

assert(param:add_param(KEY, 10, "SERVICE", 0), "UGV isolated service parameter")

-- Portable bit1 test (ArduPilot / luac 5.1 safe; avoids '&').
local function has_bit1(value)
    if type(value) ~= "number" then return false end
    return math.floor(value / 2) % 2 == 1
end

local function configured(name)
    local value = param:get("UGVB_" .. name)
    assert(value and value >= 0 and value % 1 == 0, "Configure UGVB_" .. name)
    return value
end

local function endpoints(channel, suffix)
    local apply, release = configured(suffix .. "_APPLY"), configured(suffix .. "_RELEASE")
    local prefix = "SERVO" .. channel .. "_"
    local lo, hi = param:get(prefix .. "MIN"), param:get(prefix .. "MAX")
    assert(lo and hi and lo >= 800 and hi <= 2200
           and apply >= math.max(lo, 999) and apply <= math.min(hi, 2000)
           and release >= math.max(lo, 999) and release <= math.min(hi, 2000)
           and apply ~= release, "Invalid brake endpoints on output " .. channel)
    return apply, release
end
local la, lr = endpoints(5, "L")
local ra, rr = endpoints(6, "R")
for index = 1, 16 do
    local fn = param:get("SERVO" .. index .. "_FUNCTION")
    if index == 5 or index == 6 then
        assert(fn == index + 89, "Brake output is not assigned exclusively to Lua")
    else
        assert(fn ~= 94 and fn ~= 95, "Brake function assigned to another output")
    end
end
assert(has_bit1(param:get("RC_OPTIONS") or 0), "Disable MAVLink RC overrides for trusted CH8")

-- ArduPilot passes a parsed, CRC-checked mavlink_message_t, not a wire frame.
-- Accept only the fixed MAVLink 2 NAMED_VALUE_INT packet on the dedicated link.
local function gate_packet(message, wire_name)
    if #message ~= 291 and #message ~= 298 then return nil end
    local magic, length = string.unpack("<BB", message, 3)
    if magic ~= 253 or length ~= 18 then return nil end
    local sys, comp, id, payload
    if #message == 291 then
        sys, comp, id, payload = string.unpack("<BBI3", message, 8)
    else
        sys, comp, id, payload = string.unpack("<I4BI3", message, 8)
    end
    if sys ~= 255 or comp ~= 190 or id ~= 252 then return nil end
    local sent_ms, value, name = string.unpack("<I4i4c10", message, payload)
    if name ~= wire_name or (value ~= HOLD and value ~= KEEP and value ~= RESET_RELEASE) then return nil end
    return value, sent_ms
end

local function init_gate()
    -- ArduPilot scripting rejects oversized RX queues (init(32) Р Р†РІР‚В РІР‚в„ў script error).
    mavlink:init(4, 1)
    mavlink:register_rx_msgid(252)
end

local function gate_cutoff_packet(message)
    if #message ~= 291 and #message ~= 298 then return nil end
    local magic, length = string.unpack("<BB", message, 3)
    if magic ~= 253 or length ~= 18 then return nil end
    local sys, comp, id, payload
    if #message == 291 then
        sys, comp, id, payload = string.unpack("<BBI3", message, 8)
    else
        sys, comp, id, payload = string.unpack("<I4BI3", message, 8)
    end
    if sys ~= 255 or comp ~= 190 or id ~= 252 then return nil end
    local sent_ms, value, name = string.unpack("<I4i4c10", message, payload)
    if name ~= STOP_WIRE or value ~= STOP_CUTOFF then return nil end
    return value, sent_ms
end

local function gate_traction_packet(message)
    if #message ~= 291 and #message ~= 298 then return nil end
    local magic, length = string.unpack("<BB", message, 3)
    if magic ~= 253 or length ~= 18 then return nil end
    local sys, comp, id, payload
    if #message == 291 then
        sys, comp, id, payload = string.unpack("<BBI3", message, 8)
    else
        sys, comp, id, payload = string.unpack("<I4BI3", message, 8)
    end
    if sys ~= 255 or comp ~= 190 or id ~= 252 then return nil end
    local sent_ms, value, name = string.unpack("<I4i4c10", message, payload)
    if name ~= TRACTION_WIRE then return nil end
    if type(value) ~= "number" or value ~= math.floor(value) then return nil end
    if value < -MAX_MILLI or value > MAX_MILLI then return nil end
    return value, sent_ms
end

local function gate_mt_packet(message)
    if #message ~= 291 and #message ~= 298 then return nil end
    local magic, length = string.unpack("<BB", message, 3)
    if magic ~= 253 or length ~= 18 then return nil end
    local sys, comp, id, payload
    if #message == 291 then
        sys, comp, id, payload = string.unpack("<BBI3", message, 8)
    else
        sys, comp, id, payload = string.unpack("<I4BI3", message, 8)
    end
    if sys ~= 255 or comp ~= 190 or id ~= 252 then return nil end
    local sent_ms, value, name = string.unpack("<I4i4c10", message, payload)
    if name ~= MT_WIRE then return nil end
    if type(value) ~= "number" or value ~= math.floor(value) then return nil end
    if value < 1 or value > MT_MAX_MS then return nil end
    return value, sent_ms
end

local function clear_mt_permit()
    mt_deadline = nil
end

local function clear_traction_permit()
    permit_deadline, permit_session = nil, nil
end

local function request_cutoff()
    cutoff_latched = true
    clear_mt_permit()
    clear_traction_permit()
    pcall(function()
        vehicle:set_mode(STOP_HOLD_MODE)
    end)
    pcall(function()
        if arming and arming.disarm then
            arming:disarm()
        end
    end)
end

local function gate_permit_packet(message)
    if #message ~= 291 and #message ~= 298 then return nil end
    local magic, length = string.unpack("<BB", message, 3)
    if magic ~= 253 or length ~= 18 then return nil end
    local sys, comp, id, payload
    if #message == 291 then
        sys, comp, id, payload = string.unpack("<BBI3", message, 8)
    else
        sys, comp, id, payload = string.unpack("<I4BI3", message, 8)
    end
    if sys ~= 255 or comp ~= 190 or id ~= 252 then return nil end
    local sent_ms, value, name = string.unpack("<I4i4c10", message, payload)
    if name ~= PERMIT_WIRE and name ~= START_WIRE then return nil end
    if type(value) ~= "number" or value ~= math.floor(value) then return nil end
    if value < 1 or value > PERMIT_MAX_MS then return nil end
    return value, sent_ms, name == START_WIRE
end

local function observe_cutoff(bytes, channel, received, now, link)
    if channel ~= link then return end
    local age = received and (now - received):toint()
    if age and age >= 0 and age < lease and gate_cutoff_packet(bytes) then
        cutoff_last_at = received
        owner_seen_at = received
        return true
    end
    return false
end

local function observe_traction(bytes, channel, received, now, link)
    if channel ~= link then return end
    local age = received and (now - received):toint()
    if age and age >= 0 and age < lease then
        local value = gate_traction_packet(bytes)
        if value then
            last_milli, last_at = value, received
            owner_seen_at = received
        end
    end
end

local function observe_mt(bytes, channel, received, now, link)
    if channel ~= link then return nil end
    local age = received and (now - received):toint()
    if age and age >= 0 and age < lease then
        local value = gate_mt_packet(bytes)
        if value then owner_seen_at = received end
        return value
    end
    return nil
end

local function observe_permit(bytes, channel, received, now, link)
    if channel ~= link then return nil end
    local age = received and (now - received):toint()
    if age and age >= 0 and age < lease then
        local value, session, starting = gate_permit_packet(bytes)
        if value then
            owner_seen_at = received
            return {window = value, session = session, starting = starting}
        end
    end
    return nil
end

local function traction_permit_active(now)
    if not permit_deadline then return false end
    local remain = (permit_deadline - now):toint()
    if remain <= 0 then
        clear_traction_permit()
        return false
    end
    return true
end

local function tick_cutoff(stop_seen, permit_ms)
    -- Active STOP always latches. Fresh UGVTRPRM01 may clear the latch only when
    -- STOP is not asserting in the same drain. Link loss (no Owner traffic) cuts.
    local now = millis()
    if stop_seen then
        request_cutoff()
        return
    end
    local active = traction_permit_active(now)
    if permit_ms then
        if permit_ms.starting and (not last_start_session or permit_ms.session > last_start_session) then
            last_start_session = permit_ms.session
            permit_session = permit_ms.session
            last_milli, last_at = nil, nil
            cutoff_latched = false
        elseif not active or permit_ms.session ~= permit_session then
            if not active then request_cutoff() end
            return
        end
        permit_deadline = now + math.min(permit_ms.window, lease)
        return
    end
    if active then return end
    local age = owner_seen_at and (now - owner_seen_at):toint()
    if not (owner_seen_at and age and age >= 0 and age < lease * 3) then
        -- Link loss / silent Owner: fail closed.
        request_cutoff()
        owner_seen_at = nil
        return
    end
    -- No active permit and no STOP this tick: keep prior latch (fail closed default).
    if not cutoff_latched then
        request_cutoff()
    end
end

local function mt_permit_active(now)
    if not mt_deadline then return false end
    local remain = (mt_deadline - now):toint()
    if remain <= 0 then
        clear_mt_permit()
        return false
    end
    return true
end

local function hold_throttle()
    last_milli, last_at = nil, nil
    if vehicle:get_mode() ~= GUIDED_MODE then return end
    local ok, accepted = pcall(function()
        return vehicle:set_steering_and_throttle(0, 0)
    end)
    if not ok or accepted ~= true then request_cutoff() end
end

local function ch3_conflict()
    if not rc or not rc:has_valid_input() then return true end
    local trim, deadzone = param:get("RC3_TRIM"), param:get("RC3_DZ")
    if param:get("RCMAP_THROTTLE") ~= 3 then return true end
    if not trim or not deadzone then return true end
    local pwm = rc:get_pwm(3)
    if type(pwm) ~= "number" or pwm < 800 or pwm > 2200 then return true end
    return math.abs(pwm - trim) > math.min(deadzone, 50)
end

local function brake_command_applied(left_pwm, right_pwm)
    if type(left_pwm) ~= "number" or type(right_pwm) ~= "number" then return true end
    return left_pwm == la or right_pwm == ra or left_pwm == APPLY_PWM or right_pwm == APPLY_PWM
end

local function clamp_command_duty(milli)
    if type(milli) ~= "number" or milli ~= math.floor(milli) then return 0 end
    if milli < -MAX_MILLI or milli > MAX_MILLI then return 0 end
    local duty = milli / DUTY_SCALE
    if duty > DUTY_LIMIT then duty = DUTY_LIMIT end
    if duty < -DUTY_LIMIT then duty = -DUTY_LIMIT end
    return duty
end

local function traction_blocked(left_pwm, right_pwm)
    -- Fail closed until ARM, RELEASE, and open cutoff latch.
    -- SERVICE=0 is the mission path. Active UGVTRPRM01 may also authorize
    -- GUIDED traction while WEB MANUAL holds RELEASE (service=3).
    if cutoff_latched then return true end
    if param:get("UGVB_APPLY_ONLY") == 1 then return true end
    local service = param:get("UGVB_SERVICE")
    local permit_ok = traction_permit_active(millis())
    if service ~= 0 and not permit_ok then return true end
    if not arming or not arming:is_armed() then return true end
    local mode = vehicle:get_mode()
    if mode ~= GUIDED_MODE then return true end
    if brake_command_applied(left_pwm, right_pwm) then return true end
    if ch3_conflict() then return true end
    local options = param:get("RC_OPTIONS")
    if not options or not has_bit1(options) then return true end
    return false
end

local function apply_traction_output(left_pwm, right_pwm)
    -- Single arbiter: ELRS CH3, Owner WEB milliduty 0, and AUTO UGVTRACTN1
    -- cannot command traction together. Blocked output is always 0.
    if traction_blocked(left_pwm, right_pwm) then
        hold_throttle()
        return 0
    end
    local now = millis()
    local age = last_at and (now - last_at):toint()
    if last_milli and age and age >= 0 and age < lease then
        local duty = clamp_command_duty(last_milli)
        local ok, accepted = pcall(function()
            return vehicle:set_steering_and_throttle(0, duty)
        end)
        if not ok or accepted ~= true then
            hold_throttle()
            request_cutoff()
            return 0
        end
        return duty
    end
    hold_throttle()
    return 0
end

-- Self-contained WEB MANUAL (DAY31/41 semantics) without modules/require.
-- Cutoff still forces HOLD+DISARM and zero traction; brake RELEASE follows Owner wire.
local function web_manual_update(link)
    local function apply_outputs(apply, left, right)
        SRV_Channels:set_output_pwm(94, apply and la or left)
        SRV_Channels:set_output_pwm(95, apply and ra or right)
    end
    apply_outputs(true)
    local step = configured("STEP")
    assert(link <= 31 and step > 0 and step <= 1000, "Invalid WEB MANUAL link or ramp")
    assert(configured("CH_APPLY") == 999 and configured("CH_RELEASE") == 2000
           and la == 999 and ra == 999 and lr == 2000 and rr == 2000,
           "Invalid WEB MANUAL endpoints")
    local last_hold, last_permit
    local prepared, released = false, false
    local left, right = la, ra
    local last_profile_report
    -- Packet RX freshness stays 350 ms. HOLD auth is longer so RESET after READY
    -- is not lost to Owner send throttling. Permit lease is slightly longer than
    -- Owner KEEP period so a missed RX slot does not instantly re-APPLY.
    local hold_auth, permit_lease, rx_lease = 2000, 2000, 1000
    local function fresh(now, previous, window)
        if not previous then return false end
        local age = (now - previous):toint()
        return age >= 0 and age < (window or lease)
    end
    local function report_profile(now)
        if last_profile_report and (now - last_profile_report):toint() < 1000 then return end
        local ok = pcall(function()
            gcs:send_text(6, string.format("UGVB_HOLD_RX WEB_MANUAL %u", now:toint()))
        end)
        if ok then last_profile_report = now end
    end
    local function reset_arbiter()
        prepared, released = false, false
    end
    local function update()
        local now = millis()
        if not fresh(now, last_permit, permit_lease) then
            last_permit = nil
            if not traction_permit_active(now) then reset_arbiter() end
        end
        if not fresh(now, last_hold, hold_auth) then last_hold = nil end
        -- DAY31 drain: track HOLD/RESET/KEEP separately. Same-tick KEEP must not
        -- erase an unread RESET (last-command-wins broke RELEASE+KEEP bursts).
        -- If both HOLD and RESET arrive, the newer timestamp wins.
        local hold, reset, keep
        local stop_seen, mt_ms, permit_ms
        for _ = 1, 8 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
            if observe_cutoff(bytes, channel, received, now, link) then
                stop_seen = true
            end
            observe_traction(bytes, channel, received, now, link)
            local mt_value = observe_mt(bytes, channel, received, now, link)
            if mt_value then mt_ms = mt_value end
            local p_value = observe_permit(bytes, channel, received, now, link)
            if p_value and (not permit_ms or p_value.starting) then permit_ms = p_value end
            if channel == link then
                local state = gate_packet(bytes, "UGVWEBMAN1")
                -- KEEP may sit behind STOP/cutoff NAMED_VALUE_INT in the depth-4
                -- queue; accept a longer RX age so permit refresh is not dropped.
                local ok = fresh(now, received, (state == KEEP) and rx_lease or lease)
                if ok then
                    if state == HOLD then hold = received
                    elseif state == RESET_RELEASE then reset = received
                    elseif state == KEEP then keep = received end
                end
            end
        end

        tick_cutoff(stop_seen, nil)

        -- Active traction permit: allow GUIDED+ARMED while holding RELEASE.
        -- Active STOP already latched above and must not be ignored.
        if stop_seen then
            clear_mt_permit()
            clear_traction_permit()
            request_cutoff()
            hold_throttle()
            apply_outputs(true)
            return update, period
        end

        if param:get("UGVB_SERVICE") ~= 3
           or param:get("UGVB_APPLY_ONLY") ~= 0 or arming:is_armed()
           or vehicle:get_mode() ~= 4 then
            reset_arbiter()
            apply_outputs(true)
            tick_cutoff(false, nil)
            hold_throttle()
            return update, period
        end

        local apply = true
        -- HOLD wins unless RESET is strictly newer in this drain.
        if hold and (not reset or (hold - reset):toint() >= 0) then
            reset_arbiter()
            last_hold, last_permit = hold, nil
            clear_mt_permit()
            report_profile(now)
        elseif reset and not last_permit and fresh(reset, last_hold, hold_auth) then
            -- Explicit RELEASE after recent HOLD (DAY31 sequence).
            released, prepared = true, false
            apply = false
            last_permit = reset
            last_hold = nil
            if not last_profile_report or (now - last_profile_report):toint() >= 200 then
                pcall(function()
                    gcs:send_text(6, string.format("UGVB_REL_RX WEB_MANUAL %u", now:toint()))
                end)
                last_profile_report = now
            end
        elseif released and last_permit and fresh(now, last_permit, permit_lease) then
            if keep then last_permit = keep end
            apply = false
        else
            last_permit = nil
            reset_arbiter()
            clear_mt_permit()
            apply = true
        end

        -- UGVSTOPC1 / active STOP already handled. MT permit still pauses hold_throttle.
        -- Without MT or traction permit, fail-closed traction (hold_throttle) while
        -- WEB MANUAL RELEASE remains independent of mechanical APPLY while DISARMED.
        if (not apply) and mt_ms then
            local win = mt_ms
            if win > MT_MAX_MS then win = MT_MAX_MS end
            mt_deadline = now + win
        elseif (not apply) and mt_permit_active(now) then
            -- Active MT remainder: still no disarm/hold_throttle until timeout.
        else
            clear_mt_permit()
            if not traction_permit_active(now) then
                hold_throttle()
            end
        end

        left = apply and la or math.min(left + step, lr)
        right = apply and ra or math.min(right + step, rr)
        apply_outputs(apply, left, right)
        if traction_permit_active(now) and not apply then
            apply_traction_output(left, right)
        end
        return update, period
    end
    init_gate()
    request_cutoff()
    hold_throttle()
    return update()
end

local function functional_update(link, report_hold, fallback, profile)
    local ch_apply, ch_release = configured("CH_APPLY"), configured("CH_RELEASE")
    local step = configured("STEP")
    assert(link <= 31 and step > 0 and step <= 1000, "Invalid brake link or ramp")
    assert(ch_apply >= 800 and ch_apply <= 2200 and ch_release >= 800 and ch_release <= 2200
           and math.abs(ch_apply - ch_release) >= 200, "Invalid CH8 switch points")
    local service, direct = profile == 1 or profile == 2, profile == 2
    local wire_name = direct and "UGVWEBBR01" or service and "UGVBENCH01" or "UGVBRAKE03"
    local trim, deadzone
    if service then
        trim, deadzone = param:get("RC3_TRIM"), param:get("RC3_DZ")
        assert(ch_apply == 999 and ch_release == 2000 and la == 999 and ra == 999
               and lr == 2000 and rr == 2000, "Invalid isolated service endpoints")
        assert(param:get("RCMAP_THROTTLE") == 3 and trim and trim >= 800 and trim <= 2200
               and deadzone and deadzone >= 0 and deadzone <= 200, "Invalid service CH3 profile")
    end
    local last_permit, last_apply_hold, authorized = nil, nil, false
    local web_started, profile_changed = nil, false
    local left, right = la, ra
    local function ramp(value, target)
        return value + math.max(-step, math.min(step, target - value))
    end
    local function around(pwm, point)
        return math.abs(pwm - point) <= 75
    end

    local function update()
        if fallback then
            tick_cutoff(false, nil)
            if param:get("UGVB_APPLY_ONLY") ~= 0 then
                apply_traction_output(la, ra)
                return fallback()
            end
        end
        if not fallback and (profile_changed or param:get("UGVB_SERVICE") ~= profile
                            or param:get("UGVB_APPLY_ONLY") ~= 0) then
            -- Changing source requires a new APPLY-only startup and Owner.
            profile_changed = true
            SRV_Channels:set_output_pwm(94, la)
            SRV_Channels:set_output_pwm(95, ra)
            tick_cutoff(false, nil)
            apply_traction_output(la, ra)
            return update, period
        end
        local now = millis()
        if last_permit and ((now - last_permit):toint() >= lease
                or (web_started and (now - web_started):toint() >= web_window - period)) then
            last_permit, last_apply_hold, authorized = nil, nil, false
        end
        local rc_valid = rc:has_valid_input()
        local pwm = not direct and rc_valid and rc:get_pwm(8)
        -- WEB direct (profile 2): operator authority is the Owner wire (UGVWEBBR01), not RC/ELRS.
        -- Matches Owner control-source contract: WEB skips RC health/CH3; DISARMED still required.
        local manual_apply = direct or (type(pwm) == "number" and around(pwm, ch_apply))
        local manual_release = direct or (type(pwm) == "number" and around(pwm, ch_release))
        if service and not direct then
            local throttle = rc_valid and rc:get_pwm(3)
            if arming:is_armed() or type(throttle) ~= "number"
               or throttle < 800 or throttle > 2200
               or math.abs(throttle - trim) > math.min(deadzone, 50) then
                manual_apply, manual_release = false, false
            end
        elseif service and direct and arming:is_armed() then
            manual_apply, manual_release = false, false
        end
        if not (manual_apply or manual_release) or (service and not direct and manual_apply and authorized) then
            last_permit, last_apply_hold, authorized = nil, nil, false
        end
        local hold_received = false
        local stop_seen, permit_ms
        for _ = 1, 8 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
            if observe_cutoff(bytes, channel, received, now, link) then
                stop_seen = true
            end
            observe_traction(bytes, channel, received, now, link)
            local p_value = observe_permit(bytes, channel, received, now, link)
            if p_value and (not permit_ms or p_value.starting) then permit_ms = p_value end
            local age = received and (now - received):toint()
            if channel == link and age and age >= 0 and age < lease then
                local state, sent_ms = gate_packet(bytes, wire_name)
                if state == HOLD then
                    hold_received = true
                    if authorized then last_apply_hold = nil end
                    last_permit, authorized = nil, false
                    if manual_apply then last_apply_hold = received end
                    if report_hold then report_hold(now, "FUNCTIONAL", sent_ms) end
                elseif not fallback and state == RESET_RELEASE then
                    local hold_age = last_apply_hold and (received - last_apply_hold):toint()
                    authorized = hold_age ~= nil and hold_age >= 0 and hold_age < lease
                                 and (manual_apply or manual_release)
                                 and (not service or (manual_release and not hold_received))
                                 and (not direct or not web_started)
                    if direct and authorized then web_started = received end
                    last_apply_hold = nil
                    last_permit = authorized and received or nil
                elseif not fallback and state == KEEP and last_permit then
                    last_permit = received
                end
            end
        end

        tick_cutoff(stop_seen, permit_ms)
        -- Active STOP always latched. Traction permit may hold RELEASE in GUIDED.
        local released = (not cutoff_latched) and authorized and manual_release
        if cutoff_latched or (service and not released) then
            left, right = la, ra
        else
            left = ramp(left, released and lr or la)
            right = ramp(right, released and rr or ra)
        end
        SRV_Channels:set_output_pwm(94, left)
        SRV_Channels:set_output_pwm(95, right)
        apply_traction_output(left, right)
        return update, period
    end
    return update
end

-- The staged in-process handoff remains HOLD-only until this Lua run ends.
-- A configured LINK opts the APPLY-only branch into receive-only diagnostics.
local apply_only = param:get("UGVB_APPLY_ONLY")
assert(apply_only == 0 or apply_only == 1, "Invalid UGVB_APPLY_ONLY")
if apply_only == 1 then
    assert(la == 999 and ra == 999, "Bench APPLY must be 999 on both outputs")
    local link = param:get("UGVB_LINK")
    local receiver = type(link) == "number" and link % 1 == 0 and link >= 0 and link <= 31
                     and pcall(init_gate)
    local last_report, last_phase
    local function report_hold(now, phase, sent_ms)
        if last_phase == phase and (now - last_report):toint() < 1000 then return true end
        local ok = pcall(function()
            gcs:send_text(6, string.format("UGVB_HOLD_RX %s %u", phase, sent_ms))
        end)
        if ok then last_report, last_phase = now, phase end
        return ok
    end
    local function handoff(apply)
        local now = millis()
        local reported_apply_hold = last_phase == "APPLY_ONLY"
        local fresh_hold = false
        for _ = 1, 8 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
            observe_cutoff(bytes, channel, received, now, link)
            observe_traction(bytes, channel, received, now, link)
            local age = received and (now - received):toint()
            if channel == link and age and age >= 0 and age < lease then
                local state, sent_ms = gate_packet(bytes, "UGVBRAKE03")
                if state == HOLD and report_hold(now, "APPLY_ONLY", sent_ms) then
                    fresh_hold = true
                end
            end
        end
        if reported_apply_hold and fresh_hold and param:get("UGVB_APPLY_ONLY") == 0
           and rc:has_valid_input() then
            local pwm = rc:get_pwm(8)
            local apply_point = param:get("UGVB_CH_APPLY")
            if type(pwm) == "number" and type(apply_point) == "number" and
               math.abs(pwm - apply_point) <= 75 then
                return functional_update(link, report_hold, apply)
            end
        end
    end
    local function apply()
        SRV_Channels:set_output_pwm(94, la)
        SRV_Channels:set_output_pwm(95, ra)
        tick_cutoff(false, nil)
        apply_traction_output(la, ra)
        if receiver then
            local ok, update = pcall(handoff, apply)
            if ok and update then return update, period end
        end
        return apply, period
    end
    request_cutoff()
    hold_throttle()
    return apply()
end
local link = configured("LINK")
local service = configured("SERVICE")
assert(service == 0 or service == 1 or service == 2 or service == 3, "Invalid UGVB_SERVICE")
if service == 3 then return web_manual_update(link) end
local update = functional_update(link, nil, nil, service)
init_gate()
request_cutoff()
hold_throttle()
return update()
