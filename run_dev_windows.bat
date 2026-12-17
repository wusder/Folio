@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
where py >nul 2>nul || (echo Не найден Python Launcher.& pause & exit /b 1)
py -3.13 -m venv .dev-env 2>nul
.dev-env\Scripts\python.exe -m pip install --upgrade pip
.dev-env\Scripts\python.exe -m pip install pywebview psutil numpy av sherpa-onnx
.dev-env\Scripts\python.exe app.py
pause
