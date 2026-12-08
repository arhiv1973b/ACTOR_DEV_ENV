# ============================================================
#  Установка задачи автоактивации Windows в Планировщик заданий
#  Запуск: PowerShell от имени Администратора
# ============================================================

$TASK_NAME   = "WindowsAutoActivation"
$SCRIPT_PATH = "H:\ACTOR_DEV_ENV\activate-windows.ps1"
$SCRIPTS_DIR = "C:\Users\arhiv\scripts"
$TARGET_SCRIPT = "$SCRIPTS_DIR\activate-windows.ps1"

# Создать папку для скриптов, если нужно
if (-not (Test-Path $SCRIPTS_DIR)) {
    New-Item -ItemType Directory -Path $SCRIPTS_DIR -Force | Out-Null
}

# Скопировать скрипт в надежное место
Copy-Item -Path $SCRIPT_PATH -Destination $TARGET_SCRIPT -Force
Write-Host "Скрипт скопирован в: $TARGET_SCRIPT" -ForegroundColor Cyan

# Удалить старую задачу если есть
if (Get-ScheduledTask -TaskName $TASK_NAME -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TASK_NAME -Confirm:$false
    Write-Host "Старая задача планировщика удалена."
}

# Действие: запуск PowerShell со скриптом автоактивации
$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$TARGET_SCRIPT`""

# Триггеры: при запуске системы + при входе пользователя
$triggerBoot  = New-ScheduledTaskTrigger -AtStartup
$triggerLogon = New-ScheduledTaskTrigger -AtLogOn

# Настройки задачи
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 2) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable:$false `
    -WakeToRun:$false

# Принципал: SYSTEM — работает в фоне с максимальными правами
$principal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest

# Регистрация задачи
$task = Register-ScheduledTask `
    -TaskName $TASK_NAME `
    -Action $action `
    -Trigger @($triggerBoot, $triggerLogon) `
    -Settings $settings `
    -Principal $principal `
    -Description "Автоматическая активация Windows (slmgr) при старте системы и входе пользователя"

if ($task) {
    Write-Host ""
    Write-Host "=== ЗАДАЧА АВТОАКТИВАЦИИ УСПЕШНО УСТАНОВЛЕНА ===" -ForegroundColor Green
    Write-Host "Имя задачи: $TASK_NAME"
    Write-Host "Скрипт:     $TARGET_SCRIPT"
    Write-Host "Триггеры:   При запуске системы + При входе в систему"
    Write-Host "Права:      SYSTEM (Highest)"
    Write-Host ""
    Write-Host "Для ручного запуска проверки прямо сейчас выполните:"
    Write-Host "  Start-ScheduledTask -TaskName '$TASK_NAME'" -ForegroundColor Yellow
} else {
    Write-Host "ОШИБКА при регистрации задачи." -ForegroundColor Red
}
