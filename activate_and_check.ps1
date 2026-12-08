$LogPath = "$PSScriptRoot\activation_check.log"
"--- Run at $(Get-Date) ---" | Out-File -FilePath $LogPath -Append

# 1. Windows Activation check/renew
Write-Host "Running slmgr /ato..."
$slmgrResult = cscript //nologo C:\Windows\System32\slmgr.vbs /ato 2>&1
$slmgrResult | Out-File -FilePath $LogPath -Append
$slmgrResult

# 2. SSH GitHub connectivity test
Write-Host "Running ssh -T git@github.com..."
$sshResult = ssh -T git@github.com 2>&1
$sshResult | Out-File -FilePath $LogPath -Append
$sshResult
