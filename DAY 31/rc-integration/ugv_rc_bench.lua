-- Profile 3 is a disarmed brake bench. This module never writes outputs.
local decode_rc = require("rc_input")
local Arbiter = require("rc_arbiter")

local function build(read_inputs, rc_api, profile, clock)
    local decode = decode_rc(rc_api, profile)
    local arbiter = Arbiter.new()
    local active
    local last_remote_seq = -1
    local remote_accepted = false
    local remote_seen_at, web_release_started
    local function hold(forget_source)
        arbiter:hold()
        remote_accepted = false
        web_release_started = nil
        if forget_source then active = nil end
        return true
    end

    return function()
        local state = read_inputs()
        if type(state) ~= "table" then return hold(true) end
        local seq = state.remote_seq
        local new_remote = math.type(seq) == "integer" and seq >= 0 and seq > last_remote_seq
        -- Consume packets even when their source is inactive or a guard fails.
        if new_remote then
            last_remote_seq, remote_seen_at = seq, clock()
        end
        local source = state.source
        if (source ~= "RC" and source ~= "WEB" and source ~= "AUTO")
           or state.local_stop ~= false or state.inhibit ~= false
           or state.conflict ~= false or state.traction_isolated ~= true
           or state.restart_interlock ~= true then
            return hold(true)
        end
        if source ~= active then
            hold(true)
            if state.brakes_applied == true then
                active = source
                arbiter:update({source = source, stop = true})
            end
            return true
        end

        if source == "WEB" and web_release_started
           and (clock() - web_release_started):toint() >= 15000 then
            return hold(false)
        end
        local rc_command, remote
        if source == "RC" then
            rc_command = decode()
            if not rc_command or rc_command.traction ~= 0
               or (rc_command.brake == "APPLY" and state.brakes_applied ~= true) then
                return hold(false)
            end
        else
            if state.owner_ready ~= true or state.remote_source ~= source
               or type(state.remote) ~= "table" or state.remote.fresh ~= true
               or seq ~= last_remote_seq or not remote_seen_at
               or (clock() - remote_seen_at):toint() >= 350 or state.remote.traction ~= 0 then
                return hold(false)
            end
            remote = state.remote
            if new_remote then remote_accepted = true end
            if not remote_accepted then return hold(false) end
            -- AUTO participates in source handoffs only. Mission release is out of scope.
            if source == "AUTO" then return hold(false) end
            if remote.brake == "APPLY" then
                web_release_started = nil
                if state.brakes_applied ~= true then return hold(false) end
                if not new_remote then return true end
            end
        end

        local decision = arbiter:update({source = source, stop = false,
                               rc_valid = rc_command ~= nil, rc = rc_command,
                               remote = remote,
                               release_confirmed = state.brakes_released == true})
        if source == "WEB" and not decision.apply and not web_release_started then
            web_release_started = clock()
        end
        return decision.apply
    end
end

return build
