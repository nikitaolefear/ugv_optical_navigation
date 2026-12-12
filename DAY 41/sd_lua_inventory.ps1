#Requires -Version 5.1
<#
.SYNOPSIS
  Read-only Windows inventory of Pixhawk SD Lua files.

.DESCRIPTION
  Reads APM\scripts and APM\scripts\modules. Writes results only to a Windows
  output directory. Does not write, rename, delete, format, or change attributes
  on the SD volume.

  Ordinary Windows SD attach is writable. This script refuses to inventory a
  real SD volume unless Windows reports the disk as read-only. Hardware write
  protection is required before that check can pass. A software disk read-only
  flag is not accepted as the protection method.

  -AllowDirectoryFixture is only for offline tests against a Windows folder.
  Do not use it on a live SD card.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File "DAY 41\sd_lua_inventory.ps1" -SdRoot "E:\"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$SdRoot,

    [string]$OutputDir = "",

    [switch]$AllowDirectoryFixture
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ExpectedHashes = @{
    "ugv_brake.lua"            = "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7"
    "rc_arbiter.lua"           = "21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946"
    "web_manual_command.lua"   = "727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d"
}
$ExpectedSizes = @{
    "ugv_brake.lua"            = 14370
    "rc_arbiter.lua"           = 2308
    "web_manual_command.lua"   = 892
}
$MinUnlistableLuaName = 226
$MaxNameLen = 255
$Utf8NoBom = New-Object System.Text.UTF8Encoding $false

function ConvertTo-FullPath([string]$Path) {
    return [System.IO.Path]::GetFullPath($Path)
}

function ConvertTo-LongPath([string]$Path) {
    $full = ConvertTo-FullPath $Path
    if ($full.StartsWith("\\?\")) { return $full }
    if ($full.StartsWith("\\")) { return "\\?\UNC\" + $full.Substring(2) }
    return "\\?\" + $full
}

function Test-PathIsInside([string]$Child, [string]$Parent) {
    $childFull = (ConvertTo-FullPath $Child).TrimEnd("\") + "\"
    $parentFull = (ConvertTo-FullPath $Parent).TrimEnd("\") + "\"
    return $childFull.StartsWith($parentFull, [System.StringComparison]::OrdinalIgnoreCase)
}

function Write-WindowsText([string]$Path, [string]$Text) {
    $parent = Split-Path -Parent $Path
    if (-not [System.IO.Directory]::Exists($parent)) {
        [void][System.IO.Directory]::CreateDirectory($parent)
    }
    [System.IO.File]::WriteAllText($Path, $Text, $Utf8NoBom)
}

function Get-FileSha256ReadOnly([string]$Path) {
    $longPath = ConvertTo-LongPath $Path
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::Open(
        $longPath,
        [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read,
        [System.IO.FileShare]::Read
    )
    try {
        $hash = $sha.ComputeHash($stream)
        return ([System.BitConverter]::ToString($hash) -replace "-", "").ToLowerInvariant()
    }
    finally {
        $stream.Dispose()
        $sha.Dispose()
    }
}

function Test-LuaAutoloadName([string]$Name) {
    if ([string]::IsNullOrEmpty($Name)) { return $false }
    if ($Name.Length -gt $MaxNameLen) { return $false }
    if ($Name.Contains("/") -or $Name.Contains("\")) { return $false }
    if ($Name.Length -lt 5) { return $false }
    if ($Name[0] -eq [char]".") { return $false }
    return $Name.EndsWith(".lua", [System.StringComparison]::Ordinal)
}

function Get-MavftpNeededSpace([string]$Name, [int64]$Size) {
    $digits = ([string]$Size).Length
    return 1 + $Name.Length + 1 + $digits + 1
}

function Get-EntryRecord {
    param(
        [string]$RelativeDir,
        [string]$FullPath,
        [string]$Name
    )
    $longPath = ConvertTo-LongPath $FullPath
    $isDir = [System.IO.Directory]::Exists($longPath)
    $isFile = [System.IO.File]::Exists($longPath)
    if (-not $isDir -and -not $isFile) {
        throw "Unreadable SD entry: $RelativeDir\$Name"
    }
    $info = if ($isDir) {
        New-Object System.IO.DirectoryInfo $longPath
    } else {
        New-Object System.IO.FileInfo $longPath
    }
    $attrs = [int]$info.Attributes
    $hiddenAttr = [bool]($info.Attributes -band [System.IO.FileAttributes]::Hidden)
    $systemAttr = [bool]($info.Attributes -band [System.IO.FileAttributes]::System)
    $dotHidden = $Name.StartsWith(".")
    $size = if ($isFile) { [int64]$info.Length } else { $null }
    $sha = if ($isFile) { Get-FileSha256ReadOnly $FullPath } else { $null }
    $autoload = $isFile -and ($RelativeDir -eq "APM/scripts") -and (Test-LuaAutoloadName $Name)
    $moduleLua = $isFile -and $Name.EndsWith(".lua", [System.StringComparison]::Ordinal)
    $needed = if ($isFile) { Get-MavftpNeededSpace $Name $size } else { $null }
    return [ordered]@{
        relative_dir          = $RelativeDir
        name                  = $Name
        relative_path         = ($RelativeDir.TrimEnd("/") + "/" + $Name)
        kind                  = $(if ($isDir) { "directory" } else { "file" })
        size                  = $size
        sha256                = $sha
        attributes            = $attrs
        hidden_attribute      = $hiddenAttr
        system_attribute      = $systemAttr
        dot_hidden_name       = $dotHidden
        name_length           = $Name.Length
        long_name             = ($Name.Length -ge $MinUnlistableLuaName)
        autoload_candidate    = [bool]$autoload
        module_lua            = [bool]($moduleLua -and $RelativeDir.StartsWith("APM/scripts/modules"))
        mavftp_needed_space   = $needed
        mavftp_unlistable     = $(if ($isFile) { $needed -ge 239 } else { $false })
    }
}

function Get-DirectoryEntries([string]$DirectoryPath, [string]$RelativeDir) {
    $longDir = ConvertTo-LongPath $DirectoryPath
    if (-not [System.IO.Directory]::Exists($longDir)) {
        throw "Missing directory: $RelativeDir"
    }
    $records = @()
    foreach ($entry in [System.IO.Directory]::EnumerateFileSystemEntries($longDir)) {
        $name = [System.IO.Path]::GetFileName($entry)
        $records += Get-EntryRecord -RelativeDir $RelativeDir -FullPath $entry -Name $name
    }
    return $records
}

function Get-RecursiveFileRecords([string]$DirectoryPath, [string]$RelativeDir) {
    $records = @()
    $pending = New-Object System.Collections.Generic.Queue[object]
    $pending.Enqueue(@($DirectoryPath, $RelativeDir))
    while ($pending.Count -gt 0) {
        $item = $pending.Dequeue()
        $dirPath = [string]$item[0]
        $rel = [string]$item[1]
        foreach ($record in (Get-DirectoryEntries $dirPath $rel)) {
            $records += $record
            if ($record.kind -eq "directory") {
                $childPath = Join-Path $dirPath $record.name
                $childRel = $record.relative_path
                $pending.Enqueue(@($childPath, $childRel))
            }
        }
    }
    return $records
}

function Get-DiskReadOnlyState([string]$RootPath) {
    $full = ConvertTo-FullPath $RootPath
    $root = [System.IO.Path]::GetPathRoot($full)
    if (-not $root -or $full.TrimEnd("\") -ne $root.TrimEnd("\")) {
        throw "SdRoot must be a drive root such as E:\ for a live SD inventory."
    }
    $letter = $root.Substring(0, 1)
    $partition = Get-Partition -DriveLetter $letter -ErrorAction Stop
    $disk = Get-Disk -Number $partition.DiskNumber -ErrorAction Stop
    $volume = $null
    try { $volume = Get-Volume -DriveLetter $letter -ErrorAction Stop } catch { $volume = $null }
    return [ordered]@{
        drive_letter     = $letter
        disk_number      = [int]$disk.Number
        disk_friendly    = [string]$disk.FriendlyName
        bus_type         = [string]$disk.BusType
        is_read_only     = [bool]$disk.IsReadOnly
        is_offline       = [bool]$disk.IsOffline
        partition_style  = [string]$disk.PartitionStyle
        volume_health    = $(if ($volume) { [string]$volume.HealthStatus } else { $null })
        file_system      = $(if ($volume) { [string]$volume.FileSystem } else { $null })
    }
}

if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $env:USERPROFILE "Documents\UGV-Day41-secure-20261212\sd-lua-inventory"
}

$sdFull = ConvertTo-FullPath $SdRoot
$outFull = ConvertTo-FullPath $OutputDir

if (-not [System.IO.Directory]::Exists((ConvertTo-LongPath $sdFull))) {
    throw "SdRoot does not exist: $sdFull"
}
if (Test-PathIsInside $outFull $sdFull) {
    throw "OutputDir must stay on Windows storage. Refusing to write inside SdRoot."
}
if (Test-PathIsInside $sdFull $outFull) {
    throw "SdRoot must not sit inside OutputDir."
}

$readOnly = $null
$protection = "directory-fixture"
if ($AllowDirectoryFixture) {
    $protection = "directory-fixture-not-for-live-sd"
} else {
    $readOnly = Get-DiskReadOnlyState $sdFull
    if (-not $readOnly.is_read_only) {
        throw "SD disk is writable. Attach through a hardware write-blocker or a reader whose write-protect Windows reports as IsReadOnly=True. Ordinary Windows SD attach is not accepted."
    }
    $protection = "windows-disk-isreadonly-true"
}

$scriptsDir = Join-Path $sdFull "APM\scripts"
$modulesDir = Join-Path $scriptsDir "modules"
$errors = New-Object System.Collections.Generic.List[string]
$scriptEntries = @()
$moduleEntries = @()

try {
    $scriptEntries = @(Get-DirectoryEntries $scriptsDir "APM/scripts")
} catch {
    $errors.Add("scripts_unreadable:" + $_.Exception.Message)
}
try {
    $moduleEntries = @(Get-RecursiveFileRecords $modulesDir "APM/scripts/modules")
} catch {
    $errors.Add("modules_unreadable:" + $_.Exception.Message)
}

$autoload = @($scriptEntries | Where-Object { $_.autoload_candidate })
$autoloadNames = @($autoload | ForEach-Object { $_.name } | Sort-Object)
$moduleLua = @($moduleEntries | Where-Object { $_.kind -eq "file" -and $_.name.EndsWith(".lua", [System.StringComparison]::Ordinal) })
$moduleLuaPaths = @($moduleLua | ForEach-Object { $_.relative_path } | Sort-Object)
$hidden = @($scriptEntries + $moduleEntries | Where-Object { $_.dot_hidden_name -or $_.hidden_attribute })
$longNames = @($scriptEntries + $moduleEntries | Where-Object { $_.long_name })
$unlistable = @($scriptEntries + $moduleEntries | Where-Object { $_.mavftp_unlistable })

if ($autoloadNames.Count -ne 1 -or $autoloadNames[0] -ne "ugv_brake.lua") {
    $errors.Add("unexpected_autoload_set:" + (($autoloadNames -join ",") ))
}
$expectedModulePaths = @(
    "APM/scripts/modules/rc_arbiter.lua",
    "APM/scripts/modules/web_manual_command.lua"
)
$missingModules = @($expectedModulePaths | Where-Object { $moduleLuaPaths -notcontains $_ })
$extraModules = @($moduleLuaPaths | Where-Object { $expectedModulePaths -notcontains $_ })
if ($missingModules.Count -gt 0) {
    $errors.Add("missing_module_lua:" + ($missingModules -join ","))
}
if ($extraModules.Count -gt 0) {
    $errors.Add("unexpected_module_lua:" + ($extraModules -join ","))
}

$hashChecks = @()
foreach ($pair in @(
    @{ path = (Join-Path $scriptsDir "ugv_brake.lua"); name = "ugv_brake.lua"; rel = "APM/scripts/ugv_brake.lua" },
    @{ path = (Join-Path $modulesDir "rc_arbiter.lua"); name = "rc_arbiter.lua"; rel = "APM/scripts/modules/rc_arbiter.lua" },
    @{ path = (Join-Path $modulesDir "web_manual_command.lua"); name = "web_manual_command.lua"; rel = "APM/scripts/modules/web_manual_command.lua" }
)) {
    $check = [ordered]@{
        path     = $pair.rel
        expected = $ExpectedHashes[$pair.name]
        actual   = $null
        size     = $null
        match    = $false
    }
    try {
        $check.actual = Get-FileSha256ReadOnly $pair.path
        $check.size = ([System.IO.FileInfo](ConvertTo-LongPath $pair.path)).Length
        $check.match = ($check.actual -eq $check.expected) -and ($check.size -eq $ExpectedSizes[$pair.name])
        if (-not $check.match) {
            $errors.Add("hash_mismatch:" + $pair.rel)
        }
    } catch {
        $errors.Add("hash_unreadable:" + $pair.rel)
    }
    $hashChecks += $check
}

$status = if ($errors.Count -eq 0) { "PASS" } else { "FAIL" }
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$runDir = Join-Path $outFull $stamp
[void][System.IO.Directory]::CreateDirectory($runDir)

$report = [ordered]@{
    tool                         = "DAY 41/sd_lua_inventory.ps1"
    status                       = $status
    sd_root                      = $sdFull
    output_dir                   = $runDir
    protection                   = $protection
    disk                         = $readOnly
    scripts                      = $scriptEntries
    modules                      = $moduleEntries
    autoload_lua                 = $autoloadNames
    module_lua                   = $moduleLuaPaths
    hidden_or_dot_names          = @($hidden | ForEach-Object { $_.relative_path })
    long_names                   = @($longNames | ForEach-Object { $_.relative_path })
    mavftp_unlistable            = @($unlistable | ForEach-Object { $_.relative_path })
    hashes                       = $hashChecks
    errors                       = @($errors)
    note                         = "Results were written only to Windows storage. This inventory does not restore previous 5MIN USB or 35MIN HOLD acceptance after an FC power cycle."
}

$json = $report | ConvertTo-Json -Depth 8
Write-WindowsText (Join-Path $runDir "inventory.json") $json

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("SD LUA INVENTORY $status")
$lines.Add("protection=$protection")
$lines.Add("sd_root=$sdFull")
$lines.Add("autoload_lua=" + ($autoloadNames -join ","))
$lines.Add("module_lua=" + ($moduleLuaPaths -join ","))
$lines.Add("hidden=" + ((@($hidden | ForEach-Object { $_.relative_path })) -join ","))
$lines.Add("long_names=" + ((@($longNames | ForEach-Object { $_.relative_path })) -join ","))
foreach ($check in $hashChecks) {
    $lines.Add(("hash {0} match={1} size={2} sha256={3}" -f $check.path, $check.match, $check.size, $check.actual))
}
foreach ($err in $errors) { $lines.Add("error=$err") }
Write-WindowsText (Join-Path $runDir "verdict.txt") (($lines -join "`r`n") + "`r`n")

$sumLines = @()
foreach ($record in @($scriptEntries + $moduleEntries | Where-Object { $_.kind -eq "file" })) {
    $sumLines += ("{0}  {1}" -f $record.sha256, $record.relative_path)
}
Write-WindowsText (Join-Path $runDir "SHA256SUMS") (($sumLines -join "`r`n") + "`r`n")

Write-Output ("SD_LUA_INVENTORY_{0}" -f $status)
Write-Output ("OUTPUT_DIR {0}" -f $runDir)
if ($status -ne "PASS") {
    exit 2
}
exit 0
