$taskName = "ActorPostRebootCheck"

# Action script to run after reboot
$actionScript = @"
$log = "C:\Temp\post_reboot_result.txt"
"--- Post-Reboot Check at $(Get-Date) ---" | Out-File $log -Encoding utf8
"1. Activation Status (/xpr):" | Out-File $log -Append -Encoding utf8
cscript //nologo C:\Windows\System32\slmgr.vbs /xpr | Out-File $log -Append -Encoding utf8

"2. KMS Registry Check:" | Out-File $log -Append -Encoding utf8
$sppRegPath = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform"
$kms = (Get-ItemProperty -Path $sppRegPath -Name "KeyManagementServiceName" -ErrorAction SilentlyContinue).KeyManagementServiceName
"KeyManagementServiceName: $(if($kms){$kms}else{'(empty / correct)'})" | Out-File $log -Append -Encoding utf8

"3. Drive C: Space:" | Out-File $log -Append -Encoding utf8
Get-PSDrive C | Select-Object Name, @{N='FreeGB';E={[math]::Round(`$_.Free/1GB,2)}}, @{N='UsedGB';E={[math]::Round(`$_.Used/1GB,2)}} | Out-File $log -Append -Encoding utf8

"4. SPPSVC Status:" | Out-File $log -Append -Encoding utf8
Get-Service sppsvc | Select-Object Name, Status | Out-File $log -Append -Encoding utf8

# Unregister this task automatically after run
Unregister-ScheduledTask -TaskName "$taskName" -Confirm:`$false -ErrorAction SilentlyContinue
Remove-Item `$MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue
"@

$scriptPath = "C:\Temp\run_post_reboot.ps1"
$actionScript | Out-File -FilePath $scriptPath -Encoding utf8 -Force

# Create scheduled task running as SYSTEM on startup
$trigger = New-ScheduledTaskTrigger -AtStartup
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-ExecutionPolicy Bypass -File `"$scriptPath`""
$principal = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Register-ScheduledTask -TaskName "$taskName" -Trigger $trigger -Action $action -Principal $principal -Force | Out-Null
Write-Host "Scheduled task '$taskName' created successfully."

# Now reboot the computer
Write-Host "Initiating system reboot..."
Restart-Computer -Force
