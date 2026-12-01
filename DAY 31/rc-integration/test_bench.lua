-- Run only with offline mocks. The first argument is a staged ugv_brake.lua.
local target = assert(arg[1])
local config = {
    UGVB_SERVICE = 3, UGVB_APPLY_ONLY = 0, UGVB_CH_APPLY = 999, UGVB_CH_RELEASE = 2000,
    UGVB_L_APPLY = 999, UGVB_R_APPLY = 999, UGVB_L_RELEASE = 2000, UGVB_R_RELEASE = 2000,
    SERVO5_MIN = 999, SERVO5_MAX = 2000, SERVO5_FUNCTION = 94,
    SERVO6_MIN = 999, SERVO6_MAX = 2000, SERVO6_FUNCTION = 95,
    RC_OPTIONS = 34, RCMAP_THROTTLE = 3, MODE_CH = 0, RC8_OPTION = 0,
    RC3_MIN = 1000, RC3_MAX = 2000, RC3_TRIM = 1500, RC3_DZ = 30, RC3_REVERSED = 0,
}
local state = {
    source = "WEB", local_stop = false, inhibit = false, conflict = false,
    traction_isolated = true, restart_interlock = true, brakes_applied = true,
    owner_ready = true,
}
local pwm, rf, armed, mode, time = {[3] = 1500, [8] = 999}, true, false, 4, 0
local outputs = {}
param = {add_table = function() return true end, add_param = function() return true end,
         get = function(_, name) return config[name] end}
arming = {is_armed = function() return armed end}
vehicle = {get_mode = function() return mode end}
rc = {has_valid_input = function() return rf end, get_pwm = function(_, channel) return pwm[channel] end}
SRV_Channels = {set_output_pwm = function(_, fn, value)
    assert(fn == 94 or fn == 95)
    outputs[fn] = value
end}
local stamp = {__sub = function(a, b) return {toint = function() return a.t - b.t end} end}
millis = function() return setmetatable({t = time}, stamp) end
package.preload.ugv_local_safety = function() return {read = function()
    if state.fault then error("input adapter failed") end
    return state
end} end

local checks = 0
local function expect(pwm_expected)
    assert(outputs[94] == pwm_expected and outputs[95] == pwm_expected,
           "Unexpected brake output near line " .. debug.getinfo(2, "l").currentline)
    checks = checks + 1
end

local update = dofile(target)
expect(999)
local function tick(expected, elapsed)
    time = time + (elapsed or 50)
    update = update()
    expect(expected)
end

local function remote(source, brake, reset)
    state.remote_seq = (state.remote_seq or 0) + 1
    state.remote_source = source
    state.remote = {brake = brake, reset = reset, fresh = true, traction = 0}
end

rf = false
remote("WEB", "APPLY", true)
tick(999)
remote("WEB", "RELEASE")
tick(2000)
for _ = 1, 49 do
    remote("WEB", "RELEASE")
    tick(2000, 300)
end
remote("WEB", "RELEASE")
tick(999, 300) -- Absolute WEB window even with renewed lease.
tick(999) -- No renewal on retained packet.
remote("WEB", "APPLY", true)
tick(999)
remote("WEB", "RELEASE")
tick(2000)

state.source, state.brakes_applied = "RC", false -- WEB -> RC
tick(999)
rf, pwm[8], state.brakes_applied = true, 2000, true
tick(999)
tick(999)
pwm[8] = 999
tick(999)
pwm[8] = 2000
state.owner_ready = false
tick(2000) -- RC release logic survives missing Owner only with trusted local guards.
rf = false
tick(999)
rf = true
tick(999)
pwm[8] = 999
tick(999)
pwm[3], pwm[8] = 1750, 2000
tick(999)
pwm[3] = 1500
tick(999)
pwm[8] = 999
tick(999)
pwm[8] = 2000
tick(2000)
state.conflict = true
remote("WEB", "RELEASE")
tick(999)
state.conflict = false
tick(999)
tick(999)

state.source = "WEB" -- RC -> WEB
tick(999)
state.owner_ready = true
tick(999) -- Inactive-source packet already consumed.
remote("WEB", "APPLY", true)
tick(999)
remote("WEB", "RELEASE")
tick(2000)
tick(999, 350) -- Retained packet expires even with mock freshness.
remote("WEB", "APPLY", true)
tick(999)
remote("WEB", "RELEASE")
tick(2000)
state.owner_ready = false
tick(999)
state.owner_ready = true
tick(999)

state.source, pwm[8] = "RC", 999
tick(999)
tick(999)
pwm[8] = 2000
tick(2000)
state.source = "AUTO" -- RC -> AUTO
remote("AUTO", "APPLY", true)
tick(999)
remote("AUTO", "RELEASE")
tick(999)
state.source = "RC" -- AUTO -> RC
tick(999)
tick(999)
pwm[8] = 999
tick(999)
pwm[8] = 2000
tick(2000)

state.local_stop = true
tick(999)
state.local_stop = false
tick(999)
tick(999)
pwm[8] = 999
tick(999)
pwm[8] = 2000
tick(2000)
update = dofile(target)
expect(999)
tick(999)
state.inhibit = true
tick(999)
state.inhibit = false
armed = true
tick(999)
armed = false
pwm[8] = 999
tick(999)
pwm[8] = 2000
tick(999)
pwm[8] = 999
update = dofile(target)
expect(999)
tick(999)
pwm[8] = 2000
tick(2000)
mode = 0 -- Native MANUAL is outside the bench profile.
tick(999)
mode = 4
tick(999)
pwm[8] = 999
update = dofile(target)
expect(999)
tick(999)
pwm[8] = 2000
tick(2000)
state.fault = true
tick(999)
state.fault = false
tick(999)
package.loaded.ugv_local_safety = nil
package.preload.ugv_local_safety = nil
update = dofile(target)
expect(999)
tick(999)
print(checks .. " staged owner checks passed")
