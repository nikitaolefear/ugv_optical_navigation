-- Owner AUTO traction consumer. Does not own SERVO 94/95.
-- Wire: existing Owner NAMED_VALUE_INT (msgid 252, sys 255, comp 190).
-- Name UGVTRACTN1 is the milliduty serialization of remote.traction.
-- Applies Rover vehicle:set_steering_and_throttle(0, duty); steering stays 0.
-- Channel index is UGVB_LINK (existing Owner serial). No new port.
-- Duty cap ±0.02. Invalid milliduty is rejected. Lease 350 ms.
-- Does not ARM, RELEASE, or send RC overrides.
-- DISARMED, WEB MANUAL HOLD, and brake APPLY command all force throttle 0.
-- PWM 999 is a command interlock, not physical brake proof.

local period, lease = 50, 350
local DUTY_LIMIT = 0.02
local SCALE = 10000
local MAX_MILLI = 200
local WIRE = "UGVTRACTN1"
local MANUAL = 0
local HOLD = 4
local APPLY_PWM = 999

local function hold_throttle()
    pcall(function()
        vehicle:set_steering_and_throttle(0, 0)
    end)
end

local function gate_packet(message)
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
    if name ~= WIRE then return nil end
    if type(value) ~= "number" or value ~= math.floor(value) then return nil end
    if value < -MAX_MILLI or value > MAX_MILLI then return nil end
    return value, sent_ms
end

local function configured_link()
    local value = param:get("UGVB_LINK")
    if not value or value < 0 or value > 31 or value % 1 ~= 0 then return nil end
    return value
end

local function ch3_conflict(now)
    if not rc or not rc:has_valid_input() then return false end
    local trim, deadzone = param:get("RC3_TRIM"), param:get("RC3_DZ")
    if param:get("RCMAP_THROTTLE") ~= 3 then return true end
    if not trim or not deadzone then return true end
    local pwm = rc:get_pwm(3)
    if type(pwm) ~= "number" or pwm < 800 or pwm > 2200 then return true end
    return math.abs(pwm - trim) > math.min(deadzone, 50)
end

local function brake_command_applied()
    local ok5, pwm5 = pcall(function() return SRV_Channels:get_output_pwm(94) end)
    local ok6, pwm6 = pcall(function() return SRV_Channels:get_output_pwm(95) end)
    if not ok5 or not ok6 then return true end
    if type(pwm5) ~= "number" or type(pwm6) ~= "number" then return true end
    return pwm5 == APPLY_PWM or pwm6 == APPLY_PWM
end

local last_milli, last_at

local function update()
    local link = configured_link()
    local mode = vehicle:get_mode()
    if not link or mode ~= MANUAL or mode == HOLD then
        last_milli, last_at = nil, nil
        hold_throttle()
        return update, period
    end
    if not arming or not arming:is_armed() then
        last_milli, last_at = nil, nil
        hold_throttle()
        return update, period
    end
    if param:get("UGVB_SERVICE") == 3 or param:get("UGVB_APPLY_ONLY") == 1 then
        last_milli, last_at = nil, nil
        hold_throttle()
        return update, period
    end
    if brake_command_applied() then
        last_milli, last_at = nil, nil
        hold_throttle()
        return update, period
    end
    local options = param:get("RC_OPTIONS")
    if not options or (math.floor(options) & 2) == 0 then
        last_milli, last_at = nil, nil
        hold_throttle()
        return update, period
    end
    local now = millis()
    for _ = 1, 4 do
        local bytes, channel, received = mavlink:receive_chan()
        if not bytes then break end
        if channel == link then
            local age = received and (now - received):toint() or lease
            if age >= 0 and age < lease then
                local value = gate_packet(bytes)
                if value then last_milli, last_at = value, received end
            end
        end
    end
    local age = last_at and (now - last_at):toint()
    if last_milli and age and age >= 0 and age < lease and not ch3_conflict() then
        local duty = last_milli / SCALE
        if duty > DUTY_LIMIT then duty = DUTY_LIMIT end
        if duty < -DUTY_LIMIT then duty = -DUTY_LIMIT end
        pcall(function()
            vehicle:set_steering_and_throttle(0, duty)
        end)
    else
        hold_throttle()
    end
    return update, period
end

mavlink:init(4, 1)
mavlink:register_rx_msgid(252)
hold_throttle()
return update()
