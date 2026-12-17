@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist ".build-env\Scripts\python.exe" (
  echo Сначала запусти build_windows.bat, чтобы создать build-окружение.
  pause
  exit /b 1
)
".build-env\Scripts\python.exe" -m py_compile app.py server.py
if errorlevel 1 goto :fail
".build-env\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 goto :fail
echo.
echo Python-проверки завершены.
pause
exit /b 0
:fail
echo Проверки завершились с ошибкой.
pause
exit /b 1
