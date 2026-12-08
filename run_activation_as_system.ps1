$TaskName = "ActorWinActivateTemp"
$ScriptPath = "H:\ACTOR_DEV_ENV\activate_windows_kms.bat"
$LogPath = "H:\ACTOR_DEV_ENV\secure_logs\activation_run.log"

if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}

$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$ScriptPath`" > `"$LogPath`" 2>&1"
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Register-ScheduledTask -TaskName $TaskName -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName

Write-Host "Запущено через Планировщик заданий (SYSTEM)... Ожидание 5 секунд..."
Start-Sleep -Seconds 5

$info = Get-ScheduledTaskInfo -TaskName $TaskName
Write-Host "Результат задачи (LastTaskResult): $($info.LastTaskResult)"

if (Test-Path $LogPath) {
    Write-Host "--- Содержимое лога активации ---"
    Get-Content $LogPath
}

Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
