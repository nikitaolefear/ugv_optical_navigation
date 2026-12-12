-- Functional brake arbitration. Install only in the separately approved
-- brake profile. Script outputs 94/95 must belong exclusively to 5/6.
local HOLD, KEEP, RESET_RELEASE = 0, 1, 2
local period, lease = 50, 350
-- Observability only. The selected branch is reported after it has initialized.
-- This text does not change brake outputs or RELEASE permission.
-- profile_session is captured once at Lua-state load. It is not FC-boot identity.
local profile_name, profile_ready, last_profile_report
local profile_session = millis()
local function report_profile(now)
    if not profile_name then return end
    if last_profile_report and (now - last_profile_report):toint() < 1000 then return end
    local label = profile_name
    if profile_ready == false then label = label .. " NOT_READY" end
    local ok = pcall(function()
        gcs:send_text(6, string.format("UGVB_PROFILE %s %u %u",
                                      label, profile_session:toint(), now:toint()))
    end)
    if ok then last_profile_report = now end
end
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
assert((math.floor(param:get("RC_OPTIONS") or 0) & 2) ~= 0, "Disable MAVLink RC overrides for trusted CH8")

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
    mavlink:init(4, 1)
    mavlink:register_rx_msgid(252)
end

-- WEB MANUAL receives only the Owner's dedicated wire. Legacy profiles retain
-- their original state machine and the diagnostic window.
local function web_manual_update(link)
    local function apply_outputs(apply, left, right)
        SRV_Channels:set_output_pwm(94, apply and la or left)
        SRV_Channels:set_output_pwm(95, apply and ra or right)
    end
    apply_outputs(true)
    local ready, arbiter, command = pcall(function()
        return require("rc_arbiter").new(), require("web_manual_command")
    end)
    local step = configured("STEP")
    assert(link <= 31 and step > 0 and step <= 1000, "Invalid WEB MANUAL link or ramp")
    assert(configured("CH_APPLY") == 999 and configured("CH_RELEASE") == 2000
           and la == 999 and ra == 999 and lr == 2000 and rr == 2000,
           "Invalid WEB MANUAL endpoints")
    local last_hold, last_permit
    local left, right = la, ra
    local function fresh(now, previous)
        if not previous then return false end
        local age = (now - previous):toint()
        return age >= 0 and age < lease
    end
    local function update()
        if not ready or param:get("UGVB_SERVICE") ~= 3
           or param:get("UGVB_APPLY_ONLY") ~= 0 or arming:is_armed()
           or vehicle:get_mode() ~= 4 then
            ready = false
            apply_outputs(true)
            profile_ready = false
            report_profile(millis())
            return update, period
        end
        local now = millis()
        if not fresh(now, last_permit) then
            last_permit = nil
            arbiter:hold()
        end
        if not fresh(now, last_hold) then last_hold = nil end
        local hold, reset, keep
        for _ = 1, 4 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
            if channel == link and fresh(now, received) then
                local state = gate_packet(bytes, "UGVWEBMAN1")
                if state == HOLD then hold = received
                elseif state == RESET_RELEASE then reset = received
                elseif state == KEEP then keep = received end
            end
        end

        local apply = true
        report_profile(now)
        if hold then
            -- HOLD/APPLY wins over every RELEASE/KEEP in this tick.
            arbiter:hold()
            last_hold, last_permit = hold, nil
        elseif reset and not last_permit and fresh(reset, last_hold) then
            arbiter:update(command({stop = false, fresh = true, brake = "APPLY", reset = true}))
            apply = arbiter:update(command({stop = false, fresh = true, brake = "RELEASE"})).apply
            last_hold, last_permit = nil, not apply and reset or nil
        elseif last_permit then
            if keep then last_permit = keep end
            apply = arbiter:update(command({stop = false, fresh = true, brake = "RELEASE"})).apply
            if apply then last_permit = nil end
        end
        left = apply and la or math.min(left + step, lr)
        right = apply and ra or math.min(right + step, rr)
        apply_outputs(apply, left, right)
        return update, period
    end
    if ready then
        arbiter:update(command({stop = true}))
        init_gate()
    end
    profile_name = "WEB_MANUAL"
    profile_ready = ready
    return update()
end

local function functional_update(link, report_hold, fallback, profile)
    local ch_apply, ch_release = configured("CH_APPLY"), configured("CH_RELEASE")
    local step = configured("STEP")
    assert(link <= 31 and step > 0 and step <= 1000, "Invalid brake link or ramp")
    assert(ch_apply >= 800 and ch_apply <= 2200 and ch_release >= 800 and ch_release <= 2200
           and math.abs(ch_apply - ch_release) >= 200, "Invalid CH8 switch points")
    local direct = profile == 2
    local service = profile == 1 or direct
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
            if arming:is_armed() then return end
            if param:get("UGVB_APPLY_ONLY") ~= 0 then return fallback() end
        end
        if not fallback and (profile_changed or param:get("UGVB_SERVICE") ~= profile
                            or param:get("UGVB_APPLY_ONLY") ~= 0) then
            -- Changing source requires a new APPLY-only startup and Owner.
            profile_changed = true
            SRV_Channels:set_output_pwm(94, la)
            SRV_Channels:set_output_pwm(95, ra)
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
        for _ = 1, 4 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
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

        local released = authorized and manual_release
        if service and not released then
            left, right = la, ra
        else
            left = ramp(left, released and lr or la)
            right = ramp(right, released and rr or ra)
        end
        SRV_Channels:set_output_pwm(94, left)
        SRV_Channels:set_output_pwm(95, right)
        report_profile(now)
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
        for _ = 1, 4 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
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
                profile_name = "SERVICE_" .. tostring(param:get("UGVB_SERVICE") or -1)
                profile_ready = nil
                return functional_update(link, report_hold, apply)
            end
        end
    end
    local function apply()
        if arming:is_armed() then return end
        SRV_Channels:set_output_pwm(94, la)
        SRV_Channels:set_output_pwm(95, ra)
        report_profile(millis())
        if receiver then
            local ok, update = pcall(handoff, apply)
            if ok and update then return update, period end
        end
        return apply, period
    end
    profile_name = "APPLY_ONLY"
    profile_ready = nil
    return apply()
end
local link = configured("LINK")
local service = configured("SERVICE")
assert(service == 0 or service == 1 or service == 2 or service == 3, "Invalid UGVB_SERVICE")
if service == 3 then return web_manual_update(link) end
local update = functional_update(link, nil, nil, service)
init_gate()
profile_name = "SERVICE_" .. tostring(service)
profile_ready = nil
return update()
