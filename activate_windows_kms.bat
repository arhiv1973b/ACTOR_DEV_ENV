@echo off
chcp 65001 >nul
echo ========================================================
echo  Активация Windows через KMS (Запуск от имени Администратора)
echo ========================================================

echo [1/3] Установка KMS-сервера (kms8.msguides.com)...
cscript //nologo C:\Windows\System32\slmgr.vbs /skms kms8.msguides.com

echo [2/3] Установка ключа для Windows 10/11 Professional (если требуется)...
cscript //nologo C:\Windows\System32\slmgr.vbs /ipk W269N-WFGWX-YVC9B-4J6C9-T83GX

echo [3/3] Запуск активации (/ato)...
cscript //nologo C:\Windows\System32\slmgr.vbs /ato

echo --------------------------------------------------------
echo Проверка статуса активации:
cscript //nologo C:\Windows\System32\slmgr.vbs /xpr
echo ========================================================
pause
