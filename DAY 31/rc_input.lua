-- Provide rc:has_valid_input() and rc:get_pwm() from the Pixhawk adapter.
-- Readback-derived limits are supplied by the integration profile.
local function build_decoder(rc_api, profile)
    local function pwm(value)
        return type(value) == "number" and value >= 800 and value <= 2200 and value % 1 == 0
    end

    local minimum, neutral, maximum = profile.min, profile.neutral, profile.max
    local deadband = profile.deadband
    local apply, release, tolerance = profile.apply, profile.release, profile.tolerance
    assert(pwm(minimum) and pwm(neutral) and pwm(maximum)
           and type(deadband) == "number" and deadband >= 0
           and minimum < neutral - deadband and neutral + deadband < maximum)
    assert(pwm(apply) and pwm(release) and type(tolerance) == "number"
           and tolerance >= 0 and math.abs(apply - release) > 2 * tolerance)
    assert(type(profile.reverse) == "boolean")

    return function()
        if rc_api:has_valid_input() ~= true then return nil end
        local throttle, brake = rc_api:get_pwm(3), rc_api:get_pwm(8)
        if not pwm(throttle) or not pwm(brake) or throttle < minimum or throttle > maximum then
            return nil
        end
        local request
        if math.abs(brake - apply) <= tolerance then
            request = "APPLY"
        elseif math.abs(brake - release) <= tolerance then
            request = "RELEASE"
        else
            return nil
        end
        local traction = 0
        if throttle > neutral + deadband then
            traction = (throttle - neutral - deadband) / (maximum - neutral - deadband)
        elseif throttle < neutral - deadband then
            traction = (throttle - neutral + deadband) / (neutral - minimum - deadband)
        end
        return {fresh = true, brake = request, traction = profile.reverse and -traction or traction}
    end
end

return build_decoder
