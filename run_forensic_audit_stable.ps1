<#
.SYNOPSIS
    Forensic Audit Runner for TI-ULA (Variant 5 + Error-Excluding Trigger)
.DESCRIPTION
    Executes ti_ula_audit.py with full stream capture, metadata logging,
    SHA-256 verification, and strict exit code validation without bypassing errors.
#>

$ErrorActionPreference = "Stop"
$TargetScript = "H:\ACTOR_DEV_ENV\ti_ula_audit.py"
$LogFile = "H:\ACTOR_DEV_ENV\ti_ula_audit_full.log"
$HashFile = "H:\ACTOR_DEV_ENV\ti_ula_audit_log.sha256.txt"
$MetaFile = "H:\ACTOR_DEV_ENV\ti_ula_audit_run_metadata.txt"

Write-Host "=== TI-ULA Forensic Audit Execution Trigger Started ===" -ForegroundColor Cyan

if (-not (Test-Path $TargetScript)) {
    Write-Error "CRITICAL: Target audit script not found at $TargetScript"
    exit 1
}

$start = Get-Date
Write-Host "Start Time: $start"

# Execute audit script capturing all streams (stdout + stderr)
python $TargetScript *> $LogFile
$exit = $LASTEXITCODE

$end = Get-Date
$duration = $end - $start

# Generate SHA256 hash of the log
$hashResult = Get-FileHash $LogFile -Algorithm SHA256
$hashResult | Format-List * | Out-String | Set-Content $HashFile -Encoding utf8

# Save run metadata
$metadata = @"
==================================================
TI-ULA FORENSIC AUDIT RUN METADATA
==================================================
Script: $TargetScript
Start Time (UTC): $($start.ToUniversalTime().ToString("yyyy-MM-dd HH:mm:ss"))
End Time (UTC): $($end.ToUniversalTime().ToString("yyyy-MM-dd HH:mm:ss"))
Duration: $($duration.ToString())
Exit Code: $exit
Log File: $LogFile
Log SHA256: $($hashResult.Hash)
==================================================
"@

$metadata | Out-File $MetaFile -Encoding utf8

Write-Host "Audit completed in $($duration.ToString()) with Exit Code: $exit" -ForegroundColor $(if ($exit -eq 0) { "Green" } else { "Red" })
Write-Host "Log SHA256: $($hashResult.Hash)" -ForegroundColor Yellow
Write-Host "Metadata saved to $MetaFile" -ForegroundColor Cyan

if ($exit -ne 0) {
    Write-Error "Audit failed with non-zero exit code: $exit"
    exit $exit
} else {
    Write-Host "SUCCESS: Forensic audit executed and verified successfully." -ForegroundColor Green
}
