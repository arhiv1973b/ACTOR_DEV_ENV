@echo off
chcp 65001 >nul
echo 🔄 Запуск проверки активации Windows и SSH GitHub...
cscript //nologo C:\Windows\System32\slmgr.vbs /ato
echo --------------------------------------------------
ssh -T git@github.com
pause
