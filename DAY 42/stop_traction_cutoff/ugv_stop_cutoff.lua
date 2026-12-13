-- STOP traction cutoff for Rover 4.7.2.
-- Native MANUAL writes throttle through g2.motors.set_throttle().
-- The Lua steering/throttle API is GUIDED-only and cannot intercept MANUAL.
-- Brake Lua owns SERVO 94/95 only.
-- Fail-closed action: HOLD (mode 4) and DISARM. HOLD zeros throttle.
-- DISARM makes set_throttle ignore the left stick and zeros motor output.
-- Missing or stale Owner packet UGVSTOPC1 is CUTOFF.
-- Does not ARM, RELEASE, STOP RESET, or resume motion.
-- Does not own brake outputs. Does not raise duty.

local period, lease = 50, 350
local HOLD = 4
local WIRE = "UGVSTOPC1"
local CUTOFF = 1

local last_at
local latched = true

local function request_cutoff()
    latched = true
    pcall(function()
        vehicle:set_mode(HOLD)
    end)
    pcall(function()
        if arming and arming.disarm then
            arming:disarm()
        end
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
    if value ~= CUTOFF then return nil end
    return value, sent_ms
end

local function configured_link()
    local value = param:get("UGVB_LINK")
    if not value or value < 0 or value > 31 or value % 1 ~= 0 then return nil end
    return value
end

local function update()
    local now = millis()
    local link = configured_link()
    if link then
        for _ = 1, 4 do
            local bytes, channel, received = mavlink:receive_chan()
            if not bytes then break end
            if channel == link then
                local age = received and (now - received):toint() or lease
                if age >= 0 and age < lease and gate_packet(bytes) then
                    last_at = received
                end
            end
        end
    end
    local age = last_at and (now - last_at):toint()
    local fresh = last_at and age and age >= 0 and age < lease
    -- Fail closed: no fresh cutoff heartbeat still means CUTOFF.
    -- A fresh CUTOFF packet also means CUTOFF. There is no permit value.
    request_cutoff()
    if not fresh then
        last_at = nil
    end
    return update, period
end

mavlink:init(4, 1)
mavlink:register_rx_msgid(252)
request_cutoff()
return update()
