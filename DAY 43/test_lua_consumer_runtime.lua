-- Stock Lua 5.3 with a Rover 4.7.2 API double. No hardware is accessed.
local path = assert(arg[1], "candidate path required")
local function run(apply_only, service)
    local values = {
        UGVB_LINK=0, UGVB_CH_APPLY=999, UGVB_CH_RELEASE=2000, UGVB_STEP=100,
        UGVB_L_APPLY=999, UGVB_R_APPLY=999, UGVB_L_RELEASE=2000, UGVB_R_RELEASE=2000,
        UGVB_APPLY_ONLY=apply_only, UGVB_SERVICE=service, RC_OPTIONS=34,
        RC3_TRIM=1500, RC3_DZ=30, RCMAP_THROTTLE=3
    }
    for i=1,16 do values["SERVO"..i.."_FUNCTION"]=0 end
    values.SERVO5_FUNCTION, values.SERVO6_FUNCTION = 94,95
    values.SERVO5_MIN, values.SERVO6_MIN = 999,999
    values.SERVO5_MAX, values.SERVO6_MAX = 2000,2000
    param = {add_table=function() return true end, add_param=function() return true end,
             get=function(_, key) return values[key] end}
    local mode, is_armed, disarms, refusals = 0, true, 0, 0
    local servo, queue = {}, {}
    local reply = false
    vehicle = {
        get_mode=function() return mode end,
        set_mode=function(_, value) assert(value == 4); mode=value; return true end,
        set_steering_and_throttle=function(_, steer, throttle)
            assert(steer == 0 and math.abs(throttle) <= 0.02)
            assert(mode == 15, "binding used outside Guided")
            refusals=refusals+1
            if reply == "throw" then error("fixture exception") end
            return reply
        end,
    }
    arming = {is_armed=function() return is_armed end, disarm=function()
        is_armed=false; disarms=disarms+1; return true
    end}
    rc = {has_valid_input=function() return false end, get_pwm=function() return nil end}
    gcs = {send_text=function() end}
    SRV_Channels = {set_output_pwm=function(_, fn, pwm) servo[fn]=pwm end}
    mavlink = {init=function() end, register_rx_msgid=function(_, id) assert(id==252) end,
               receive_chan=function()
                   if #queue > 0 then return table.unpack(table.remove(queue,1)) end
               end}
    local tick = 0
    local time_mt = {}
    time_mt.__sub=function(a,b) return {toint=function() return a.value-b.value end} end
    local function time(value) return setmetatable({value=value},time_mt) end
    millis = function() return time(tick) end
    local function packet(name, value)
        local data = string.rep("\0",2)..string.pack("<BB",253,18)..string.rep("\0",3)..
                     string.pack("<BBI3I4i4c10",255,190,252,tick,value,name)
        return data..string.rep("\0",291-#data)
    end
    local update, period = assert(loadfile(path))()
    assert(period==50 and type(update)=="function")
    for _, frame in ipairs({
        {packet("UGVTRACTN1",200),0,time(50)},      -- fresh traction request
        {packet("UGVSTOPC1",1),0,time(100)},       -- fresh STOP
        {packet("UGVWEBBR01",2),0,time(150)},      -- RELEASE under cutoff
        {packet("UGVTRACTN1",200),1,time(200)},    -- wrong link
        {packet("UGVTRACTN1",200),0,time(-200)},   -- stale packet
    }) do
        tick=tick+50
        queue[1]=frame
        update, period=update()
        assert(mode==4 and not is_armed and servo[94]==999 and servo[95]==999)
    end
    tick=tick+500
    update()
    assert(disarms>0 and refusals==0 and servo[94]==999 and servo[95]==999)
    -- Inspect the isolated API boundary without clearing any production gate.
    local function find(fn, name, seen)
        if seen[fn] then return nil end
        seen[fn]=true
        for i=1,math.huge do
            local key, value=debug.getupvalue(fn,i)
            if not key then return nil end
            if key==name then return value end
            if type(value)=="function" then
                local result=find(value,name,seen)
                if result then return result end
            end
        end
    end
    local command=assert(find(update,"command_guided_throttle",{}))
    assert(command(0)==false and refusals==0)
    mode=0
    assert(command(0.02)==false and refusals==0)
    mode, reply=15,true
    assert(command(0.02)==true and refusals==1)
    reply=false
    assert(command(-0.02)==false and refusals==2 and mode==4 and not is_armed)
    mode, reply=15,"throw"
    assert(command(0)==false and refusals==3 and mode==4 and not is_armed)
    update()
    assert(refusals==3 and servo[94]==999 and servo[95]==999)
end
run(1,0)
run(0,2)
print("PASS: APPLY-only, functional cutoff, fresh STOP, blocked RELEASE/traction, wrong link and expired lease; Guided API acceptance, false and exception")
