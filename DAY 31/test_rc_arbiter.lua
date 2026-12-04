local Arbiter = dofile("DAY 31/rc_arbiter.lua")
local cases = 0
local function check(actual, apply, traction, permit)
    assert(actual.apply == apply and actual.traction == traction and actual.permit == permit)
    cases = cases + 1
end

local arbiter = Arbiter.new()
local input = {source = "RC", rc_valid = true, stop = false,
               rc = {fresh = true, brake = "RELEASE", traction = 0}}
local function tick(apply, traction, permit)
    check(arbiter:update(input), apply, traction, permit)
end

tick(true, 0, false) -- Source handoff.
tick(true, 0, false) -- Power on with CH8 already in RELEASE.
input.rc.brake = "APPLY"
input.rc.traction = 0.5
tick(true, 0, false)
input.rc.brake = "RELEASE"
input.rc.traction = 0
tick(true, 0, false)
input.rc.brake = "APPLY"
tick(true, 0, false)
input.rc.brake = "RELEASE"
tick(false, 0, false)
tick(false, 0, false)
input.release_confirmed = true
tick(false, 0, false)
input.rc.traction = 0.7
tick(false, 0.7, true)
input.rc_valid = false
tick(true, 0, false)
input.rc_valid = true
tick(true, 0, false)
input.rc.traction = 0
tick(true, 0, false)

input.rc_valid = false
for _, source in ipairs({"WEB", "AUTO"}) do
    input.source = source
    input.remote = {fresh = true, brake = "APPLY", traction = 0, reset = true}
    tick(true, 0, false)
    tick(true, 0, false)
    input.remote.brake = "RELEASE"
    tick(false, 0, false)
    tick(false, 0, false)
    if source == "WEB" then
        tick(false, 0, false)
        input.remote.traction = -0.2
        tick(true, 0, false)
    else
        input.remote.traction = -0.2
        tick(false, -0.2, true)
    end
    input.stop = true
    tick(true, 0, false)
    input.stop = false
    tick(true, 0, false)
    input.remote.brake = "APPLY"
    input.remote.traction = 0
    tick(true, 0, false)
    input.remote.brake = "RELEASE"
    input.remote.fresh = false
    tick(true, 0, false)
    input.remote.fresh = true
    tick(true, 0, false)
    input.remote.traction = 0 / 0
    tick(true, 0, false)
end
print(cases .. " arbiter checks passed")
