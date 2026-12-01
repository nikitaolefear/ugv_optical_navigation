local build_decoder = dofile("DAY 31/rc_input.lua")
local link, throttle, brake = true, 1500, 1000
local rc = {
    has_valid_input = function() return link end,
    get_pwm = function(_, channel)
        if channel == 3 then return throttle end
        assert(channel == 8)
        return brake
    end,
}
local profile = {min = 1000, neutral = 1500, max = 2000, deadband = 20,
                 apply = 1000, release = 2000, tolerance = 75, reverse = false}
local decode = build_decoder(rc, profile)
assert(decode().brake == "APPLY" and decode().traction == 0)
throttle, brake = 2000, 2000
assert(decode().brake == "RELEASE" and decode().traction == 1)
throttle = 1000
assert(decode().traction == -1)
link = false
assert(decode() == nil)
link, brake = true, 1500
assert(decode() == nil)
throttle, brake = 2001, 1000
assert(decode() == nil)
throttle = nil
assert(decode() == nil)
profile.tolerance = 500
assert(not pcall(build_decoder, rc, profile))
print("8 decoder checks passed")
