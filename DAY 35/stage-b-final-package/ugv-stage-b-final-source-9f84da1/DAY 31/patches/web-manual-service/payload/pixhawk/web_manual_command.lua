-- WEB MANUAL command for the single Pixhawk output owner.
-- Does not call set_output_pwm. Servo 5/6 stay with ugv_brake.lua.
-- Codex arbiter (1f96254) accepts this only as source "WEB", traction 0.
local function web_manual_command(state)
    if type(state) ~= "table" then
        state = {}
    end
    -- Missing STOP is STOP. Only an explicit false releases the latch.
    local stopped = state.stop ~= false
    local fresh = (not stopped) and state.fresh == true
    local release = fresh and state.brake == "RELEASE"
    return {
        source = "WEB",
        stop = stopped,
        rc_valid = false,
        release_confirmed = false,
        remote = {
            fresh = fresh,
            brake = release and "RELEASE" or "APPLY",
            traction = 0,
            reset = (not release) and fresh and state.reset == true,
        },
    }
end

return web_manual_command
