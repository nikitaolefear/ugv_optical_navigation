-- Pure Lua decision logic for the single Pixhawk output owner.
-- Inputs describe this tick. The adapter owns freshness and PWM decoding.
local Arbiter = {}
Arbiter.__index = Arbiter

function Arbiter.new()
    return setmetatable({source = nil, prepared = false, released = false,
                         confirmed = false}, Arbiter)
end

function Arbiter:hold()
    self.prepared = false
    self.released = false
    self.confirmed = false
    return {apply = true, traction = 0, permit = false}
end

function Arbiter:update(input)
    local source = input.source
    if source ~= self.source then
        self.source = source
        return self:hold()
    end
    if input.stop ~= false then return self:hold() end

    local command
    if source == "RC" then
        if input.rc_valid ~= true then return self:hold() end
        command = input.rc
    elseif source == "WEB" or source == "AUTO" then
        command = input.remote
    end
    if not command or command.fresh ~= true then return self:hold() end

    local traction = command.traction
    if type(traction) ~= "number" or not (traction >= -1 and traction <= 1) then
        return self:hold()
    end

    if source == "WEB" and traction ~= 0 then return self:hold() end

    if command.brake == "APPLY" then
        local result = self:hold()
        self.prepared = traction == 0 and (source == "RC" or command.reset == true)
        return result
    end
    if command.brake ~= "RELEASE" then return self:hold() end

    if not self.released then
        if not self.prepared or traction ~= 0 then return self:hold() end
        self.prepared = false
        self.released = true
        -- A previous release indication cannot authorize traction this tick.
        return {apply = false, traction = 0, permit = false}
    end
    if input.release_confirmed ~= true then
        if self.confirmed then return self:hold() end
        -- Keep holding zero while the actuator is moving.
        return {apply = false, traction = 0, permit = false}
    end
    if not self.confirmed then
        if traction ~= 0 then return self:hold() end
        self.confirmed = true
        return {apply = false, traction = 0, permit = false}
    end
    return {apply = false, traction = traction, permit = source ~= "WEB"}
end

return Arbiter
