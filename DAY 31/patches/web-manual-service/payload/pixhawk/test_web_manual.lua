-- Offline profile 3. No Pixhawk, serial, or PWM hardware.
-- Run from the payload directory: lua pixhawk/test_web_manual.lua
local now, pwm, rc_valid, throttle, armed, queue = 0, 999, false, 1500, false, {}
package.path = "./pixhawk/?.lua;" .. package.path
local mode = 4
vehicle = {get_mode = function() return mode end}
local left, right, ch8_reads = nil, nil, 0
local config = {
    UGVB_LINK = 0, UGVB_CH_APPLY = 999, UGVB_CH_RELEASE = 2000,
    UGVB_L_APPLY = 999, UGVB_L_RELEASE = 2000,
    UGVB_R_APPLY = 999, UGVB_R_RELEASE = 2000, UGVB_STEP = 1000,
    UGVB_APPLY_ONLY = 0, UGVB_SERVICE = 3,
    SERVO5_MIN = 999, SERVO5_MAX = 2000, SERVO5_FUNCTION = 94,
    SERVO6_MIN = 999, SERVO6_MAX = 2000, SERVO6_FUNCTION = 95,
    RC_OPTIONS = 34, RCMAP_THROTTLE = 3, RC3_TRIM = 1500, RC3_DZ = 30,
}
param = {add_table = function() return true end, add_param = function() return true end,
         get = function(_, name) return config[name] or 0 end}
arming = {is_armed = function() return armed end}
rc = {has_valid_input = function() return rc_valid end,
      get_pwm = function(_, channel)
          if channel == 8 then
              ch8_reads = ch8_reads + 1
              error("WEB manual consulted CH8")
          end
          assert(channel == 3)
          return throttle
      end}
mavlink = {init = function() queue = {} end,
           register_rx_msgid = function(_, id) assert(id == 252) end,
           receive_chan = function() return table.unpack(table.remove(queue, 1) or {}) end}
SRV_Channels = {set_output_pwm = function(_, fn, value)
    if fn == 94 then left = value elseif fn == 95 then right = value else error("wrong output") end
end}
local meta = {}
local function stamp(value) return setmetatable({value = value}, meta) end
meta.__sub = function(a, b) return stamp(a.value - b.value) end
meta.__index = {toint = function(self) return self.value end}
millis = function() return stamp(now) end

local function rx(state, wire, age)
    local message = string.pack("<I2BBBBBBBI3I4i4c10", 0, 253, 18, 0, 0, 0,
                                255, 190, 252, now, state, wire or "UGVWEBMAN1")
    queue[#queue + 1] = {message .. string.rep("\0", 291 - #message), 0, stamp(now - (age or 0))}
end
local function read(l, r)
    assert(left == l and right == r, "PWM " .. tostring(left) .. "/" .. tostring(right))
end
local update = dofile("pixhawk/ugv_brake.lua")
local function tick(elapsed)
    now = now + (elapsed or 50)
    update()
end
local function hold()
    rx(0); tick(); read(999, 999)
end
local function release()
    hold()
    rx(2); tick(); tick() -- step is capped at 1000; 999 → 2000 needs two passes
    read(2000, 2000)
end

read(999, 999)
rx(2); tick(); read(999, 999) -- RESET without a prior HOLD does not release.
release()
rx(1, "UGVBENCH01"); rx(1, "UGVWEBBR01"); tick(); read(2000, 2000) -- foreign wires are ignored
for _ = 1, 200 do
    rx(1); tick(100); read(2000, 2000) -- 20 s of KEEP, no 15 s diagnostic cap
end
assert(ch8_reads == 0, "CH8 was read")
tick(350); read(999, 999) -- lease loss applies
rx(1); tick(); read(999, 999) -- restored KEEP does not release
release() -- a new explicit HOLD+RESET does
rc_valid = false
rx(1); tick(); read(2000, 2000) -- ELRS loss is not a brake stop in this profile
rc_valid = true
pwm = 2000
rx(1); tick(); read(2000, 2000) -- connected CH8 RELEASE is not a command
pwm = 999
rx(1); tick(); read(2000, 2000) -- connected CH8 APPLY is not a command
rx(0); tick(); read(999, 999) -- WEB HOLD/APPLY is immediate
release()
armed = true; rx(1); tick(); read(999, 999)
armed = false; rx(1); tick(); read(999, 999) -- arming clear does not re-release
update = dofile("pixhawk/ugv_brake.lua")
rx(1); rx(2); tick(); read(999, 999) -- no permit across Lua restart
rx(0); rx(2); tick(); read(999, 999) -- APPLY wins same callback
release()
rx(0); rx(1); rx(2); tick(); read(999, 999)
release()
mode = 0; rx(1); tick(); read(999, 999)
mode = 4; rx(0); tick(); rx(2); tick(); read(999, 999)

config.UGVB_SERVICE = 1
rx(2); tick(); read(999, 999) -- profile change forces APPLY
config.UGVB_SERVICE = 4
assert(not pcall(dofile, "pixhawk/ugv_brake.lua"))
print("Pixhawk WEB manual service: OK")
