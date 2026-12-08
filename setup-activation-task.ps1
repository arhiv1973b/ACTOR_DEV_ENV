<#
.SYNOPSIS
    Registers a Windows Scheduled Task to periodically run Windows re-activation and GitHub SSH connectivity test.
#>

$TaskName = "ActorWindowsReactivationTask"
$ScriptPath = "$PSScriptRoot\activate_and_check.ps1"
$WorkingDirectory = $PSScriptRoot

$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-ExecutionPolicy Bypass -File `"$ScriptPath`"" -WorkingDirectory $WorkingDirectory
$Trigger = New-ScheduledTaskTrigger -AtStartup
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
$Principal = New-ScheduledTaskPrincipal -UserId "$env:USERNAME" -LogonType Interactive -RunLevel Highest

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Principal $Principal -Force

Write-Host "Windows Scheduled Task '$TaskName' registered successfully." -ForegroundColor Green
