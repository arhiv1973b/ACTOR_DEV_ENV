# ============================================================
#  Windows Auto-Activation Script
# ============================================================
$ErrorActionPreference = 'Stop'
$LogFile = "C:\Users\arhiv\scripts\windows_activation.log"
$LogDir = Split-Path $LogFile -Parent
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

$Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "[$Timestamp] Запуск автоактивации Windows..."

try {
    # Установка ключа продукта
    $ipkResult = cscript //nologo C:\Windows\System32\slmgr.vbs /ipk VK7JG-NPHTM-C97JM-9MPGT-3V66T 2>&1
    Add-Content -Path $LogFile -Value "[$Timestamp] /ipk: $ipkResult"
    
    Start-Sleep -Seconds 3

    # Запрос активации
    $atoResult = cscript //nologo C:\Windows\System32\slmgr.vbs /ato 2>&1
    Add-Content -Path $LogFile -Value "[$Timestamp] /ato: $atoResult"
    
    Write-Host "[$Timestamp] Активация Windows выполнена успешно." -ForegroundColor Green
} catch {
    $err = $_.Exception.Message
    Add-Content -Path $LogFile -Value "[$Timestamp] ОШИБКА: $err"
    Write-Error "Ошибка активации: $err"
}
