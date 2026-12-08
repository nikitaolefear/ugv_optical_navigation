# DAY 37 — D6.5 offline acceptance

Date: 08.12.2026.

Base: `da432e214cf11f5774224c3184b9c49671c0e4c1`.
Branch: `feature/ugv-day37-stage-d65-offline-acceptance`.

The sealed package was not modified. `ugv-stage-cd-d64.zip` is still 120569 bytes, `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.

## This Windows machine

- Windows 11 Pro, build 26200, x64, Lenovo 83JE.
- `wsl --status`, `wsl --version`, and `wsl --list --verbose` all report that WSL is not installed.
- A hypervisor is already present. Virtualization-based security is running. WMI `VirtualizationFirmwareEnabled` and SLAT are False, which is the view from a system where the hypervisor already owns those bits. It is not a BIOS reading.
- Optional-feature state was not read. `Get-WindowsOptionalFeature` requires elevation, and this session is not an administrator.
- Free space: about 313.7 GB on C and 492.1 GB on D.
- Docker, Podman, and VirtualBox are not installed.
- No component was enabled. The laptop was not rebooted.

## Acceptance

There is no isolated Linux with systemd, so the installer was not run. PACKAGE ACCEPTANCE stays BLOCKED. The operator commands and the Linux procedure are in `DAY 37/stage-d65/OFFLINE-LINUX-ACCEPTANCE-RUNBOOK.md`.

That procedure builds the Stage B staged tree from the private baseline and the existing D6.3 staged candidate, keeps the three stub units inactive, and creates the inhibit marker only inside the distro. It does not attach USB, serial, a camera, or actuators. The private baseline is not added to git.

POWER1 remains PENDING. Hardware acceptance remains PENDING. LIVE INSTALLATION remains BLOCKED. LIVE MISSION remains BLOCKED. The Raspberry Pi and the Pixhawk were not contacted.
