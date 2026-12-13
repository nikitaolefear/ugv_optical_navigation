-- AUTO traction command for the existing Codex arbiter.
-- Parallel to web_manual_command.lua. WEB stays traction 0. AUTO may carry
-- signed duty in [-0.02, 0.02] as remote.traction (arbiter range is [-1, 1]).
-- Brake PWM and ARM stay outside this table.
local DUTY_LIMIT = 0.02

local function cap(duty)
    if type(duty) ~= "number" or duty ~= duty then return 0 end
    if duty > DUTY_LIMIT then return DUTY_LIMIT end
    if duty < -DUTY_LIMIT then return -DUTY_LIMIT end
    return duty
end

local function auto_traction_command(state)
    if type(state) ~= "table" then
        state = {}
    end
    local stopped = state.stop ~= false
    local cutoff = state.cutoff ~= false
    local fresh = (not stopped) and (not cutoff) and state.fresh == true
    local release = fresh and state.brake == "RELEASE"
    local duty = 0
    if fresh and not stopped and not cutoff then
        duty = cap(state.traction)
    end
    return {
        source = "AUTO",
        stop = stopped,
        rc_valid = false,
        release_confirmed = state.release_confirmed == true,
        remote = {
            fresh = fresh,
            brake = release and "RELEASE" or "APPLY",
            traction = duty,
            reset = (not release) and fresh and state.reset == true,
        },
    }
end

return auto_traction_command
