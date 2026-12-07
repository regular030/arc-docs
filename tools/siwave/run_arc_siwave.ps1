#requires -Version 5.1
<#
.SYNOPSIS
Inspect and solve the ARC motherboard with the repository's SIwave runner.
.DESCRIPTION
Run from an open PowerShell window. Use -InspectOnly to get the imported
inventory and validation logs before completing motherboard.local.json.
A solve run reads any enabled native AC impedance and near-field setups from
that same configuration and reports their status in the new run directory.
#>
[CmdletBinding()]
param(
    [string]$BoardInput,
    [string]$AnsysRoot,
    [ValidateSet('2026.1', '2026.2')]
    [string]$AnsysVersion,
    [string]$PythonExe,
    [string]$Config,
    [ValidateRange(1, 2147483647)]
    [int]$Cpus = 2,
    [ValidateRange(1, 2147483647)]
    [int]$TimeoutSeconds = 3600,
    [switch]$InspectOnly
)

$ErrorActionPreference = 'Stop'
$runDirectory = $null
try {
    $repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
    $helper = Join-Path $PSScriptRoot 'run_arc_siwave.py'
    $runs = Join-Path $repo 'hardware\motherboard\simulation\runs'
    $timestamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    $name = '{0}-{1}' -f $timestamp, [Guid]::NewGuid().ToString('N').Substring(0, 8)
    [void][System.IO.Directory]::CreateDirectory($runs)
    $runDirectory = (New-Item -Path (Join-Path $runs $name) -ItemType Directory).FullName
    Write-Host "Run directory: $runDirectory"

    $candidates = @()
    if ($PythonExe) {
        $candidates += @{ Command = (Get-Item -LiteralPath $PythonExe).FullName; Prefix = @() }
    } else {
        $py = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($py) {
            foreach ($release in @('3.12', '3.13', '3.11', '3.14', '3.10')) {
                $candidates += @{ Command = $py.Source; Prefix = @("-$release") }
            }
        }
        $candidates += @(Get-Command python.exe -All -CommandType Application -ErrorAction SilentlyContinue |
            Where-Object { $_.Source -notlike '*\Microsoft\WindowsApps\*' } |
            ForEach-Object { @{ Command = $_.Source; Prefix = @() } })
    }
    $probe = "import platform, sys, sysconfig; assert sys.implementation.name == 'cpython' and (3, 10) <= sys.version_info[:2] <= (3, 14) and platform.machine().lower() in ('amd64', 'x86_64') and sys.maxsize > 2**32 and not sysconfig.get_config_var('Py_GIL_DISABLED'); print(sys.executable)"
    $python = $null
    foreach ($candidate in $candidates) {
        $prefix = $candidate.Prefix
        try {
            $resolved = & $candidate.Command @prefix -I -c $probe 2>$null
            if ($LASTEXITCODE -eq 0 -and $resolved -and (Test-Path -LiteralPath $resolved -PathType Leaf)) {
                $python = $resolved
                break
            }
        } catch {
            # Continue looking if this Python launcher entry cannot start.
        }
    }
    if (-not $python) {
        throw 'No compatible x64 CPython (3.10-3.14) found. Use a user-scope Python 3.12 installation or pass -PythonExe with the full path to a compatible python.exe.'
    }

    $arguments = @('--run-directory', $runDirectory, '--cpus', "$Cpus",
        '--timeout-seconds', "$TimeoutSeconds")
    if ($BoardInput) { $arguments += @('--board-input', $BoardInput) }
    if ($AnsysRoot) { $arguments += @('--ansys-root', $AnsysRoot) }
    if ($AnsysVersion) { $arguments += @('--ansys-version', $AnsysVersion) }
    if ($Config) { $arguments += @('--config', $Config) }
    if ($InspectOnly) { $arguments += '--inspect-only' }

    & $python -E -s -B -u $helper @arguments
    $code = $LASTEXITCODE
    $summary = Join-Path $runDirectory 'summary.md'
    if (-not (Test-Path -LiteralPath $summary -PathType Leaf)) {
        throw "The Python launcher stopped before writing a summary (exit code $code)."
    }
    Write-Host "Summary: $summary"
    if ($code -ne 0) {
        Write-Host "Launcher returned exit code $code. See the summary and logs." -ForegroundColor Yellow
    }
    $global:LASTEXITCODE = $code
} catch {
    $message = $_.Exception.Message
    Write-Host "SIwave launcher failed: $message" -ForegroundColor Red
    if ($runDirectory) {
        $summary = Join-Path $runDirectory 'summary.md'
        if (-not (Test-Path -LiteralPath $summary)) {
            Set-Content -LiteralPath $summary -Encoding UTF8 -Value @(
                '# ARC motherboard SIwave run', '', "Launcher startup failed: $message",
                '', 'All analyses skipped.'
            )
        }
    }
    $global:LASTEXITCODE = 1
}
