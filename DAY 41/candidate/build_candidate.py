"""Build the observability candidate from the accepted ugv_brake.lua.

The accepted file is read and left unchanged. The candidate adds only the
branch report. Brake outputs and RELEASE permission stay as they are.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "DAY 31" / "patches" / "web-manual-service" / "payload" / "pixhawk" / "ugv_brake.lua"
TARGET = Path(__file__).resolve().parent / "ugv_brake.lua"

REPLACEMENTS = (
    (
        "local period, lease = 50, 350\n",
        """local period, lease = 50, 350
-- Observability only. The selected branch is reported after it has initialized.
-- This text does not change brake outputs or RELEASE permission.
-- profile_session is captured once at Lua-state load. It is not FC-boot identity.
local profile_name, profile_ready, last_profile_report
local profile_session = millis()
local function report_profile(now)
    if not profile_name then return end
    if last_profile_report and (now - last_profile_report):toint() < 1000 then return end
    local label = profile_name
    if profile_ready == false then label = label .. " NOT_READY" end
    local ok = pcall(function()
        gcs:send_text(6, string.format("UGVB_PROFILE %s %u %u",
                                      label, profile_session:toint(), now:toint()))
    end)
    if ok then last_profile_report = now end
end
""",
    ),
    (
        """        if not ready or param:get("UGVB_SERVICE") ~= 3
           or param:get("UGVB_APPLY_ONLY") ~= 0 or arming:is_armed()
           or vehicle:get_mode() ~= 4 then
            ready = false
            apply_outputs(true)
            return update, period
        end
""",
        """        if not ready or param:get("UGVB_SERVICE") ~= 3
           or param:get("UGVB_APPLY_ONLY") ~= 0 or arming:is_armed()
           or vehicle:get_mode() ~= 4 then
            ready = false
            apply_outputs(true)
            profile_ready = false
            report_profile(millis())
            return update, period
        end
""",
    ),
    (
        """        local apply = true
        if hold then
""",
        """        local apply = true
        report_profile(now)
        if hold then
""",
    ),
    (
        """    if ready then
        arbiter:update(command({stop = true}))
        init_gate()
    end
    return update()
""",
        """    if ready then
        arbiter:update(command({stop = true}))
        init_gate()
    end
    profile_name = "WEB_MANUAL"
    profile_ready = ready
    return update()
""",
    ),
    (
        """        SRV_Channels:set_output_pwm(94, left)
        SRV_Channels:set_output_pwm(95, right)
        return update, period
""",
        """        SRV_Channels:set_output_pwm(94, left)
        SRV_Channels:set_output_pwm(95, right)
        report_profile(now)
        return update, period
""",
    ),
    (
        """                return functional_update(link, report_hold, apply)
""",
        """                profile_name = "SERVICE_" .. tostring(param:get("UGVB_SERVICE") or -1)
                profile_ready = nil
                return functional_update(link, report_hold, apply)
""",
    ),
    (
        """        SRV_Channels:set_output_pwm(94, la)
        SRV_Channels:set_output_pwm(95, ra)
        if receiver then
""",
        """        SRV_Channels:set_output_pwm(94, la)
        SRV_Channels:set_output_pwm(95, ra)
        report_profile(millis())
        if receiver then
""",
    ),
    (
        """    return apply()
end
local link = configured("LINK")
""",
        """    profile_name = "APPLY_ONLY"
    profile_ready = nil
    return apply()
end
local link = configured("LINK")
""",
    ),
    (
        """local update = functional_update(link, nil, nil, service)
init_gate()
return update()
""",
        """local update = functional_update(link, nil, nil, service)
init_gate()
profile_name = "SERVICE_" .. tostring(service)
profile_ready = nil
return update()
""",
    ),
)


def build():
    text = SOURCE.read_text(encoding="utf-8")
    for old, new in REPLACEMENTS:
        if old not in text:
            raise SystemExit("accepted script anchor missing")
        text = text.replace(old, new, 1)
    TARGET.write_bytes(text.encode("utf-8"))
    return TARGET


if __name__ == "__main__":
    print(build())
