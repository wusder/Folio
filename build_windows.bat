@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
title Folio — автоматическая сборка установщика
echo Старый сборщик заменён. Запускаю полный автоматический сборщик установщика Folio...
call "%~dp0build_installer.bat"
exit /b %errorlevel%
