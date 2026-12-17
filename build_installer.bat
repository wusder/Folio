@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0" || goto :root_error
set "PROJECTDIR=%CD%"
title Folio Desktop — автоматическая сборка установщика
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONNOUSERSITE=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_DEFAULT_TIMEOUT=60"

findstr /x /c:"1.4.9" "%~dp0BUILDER_VERSION.txt" >nul
if errorlevel 1 goto :version_error

set "PYVER=3.13.17"
set "PYDIR=%PROJECTDIR%\.builder-python"
set "PYINSTALLER=%PROJECTDIR%\redist\python-%PYVER%-amd64.exe"
set "WEBVIEWINSTALLER=%PROJECTDIR%\redist\MicrosoftEdgeWebView2Setup.exe"
set "VCINSTALLER=%PROJECTDIR%\redist\vc_redist.x64.exe"
set "BUILDPY=%PYDIR%\python.exe"
set "BUILDENV=%PROJECTDIR%\.build-env"
set "VENV=%BUILDENV%\Scripts\python.exe"
set "ISCC="
set "PAGEFLIP=%PROJECTDIR%\assets\page-flip.browser.js"
set "PAGEFLIPLICENSE=%PROJECTDIR%\assets\PAGE_FLIP_LICENSE.txt"

rem Each build gets a unique output tree. No old build/dist folder is deleted.
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss_fff"') do set "BUILD_ID=%%I"
if not defined BUILD_ID set "BUILD_ID=%RANDOM%_%RANDOM%_%RANDOM%"
set "RUNROOT=%PROJECTDIR%\build-runs\%BUILD_ID%"
set "DISTDIR=%RUNROOT%\dist"
set "WORKDIR=%RUNROOT%\work"
set "SPECDIR=%RUNROOT%\spec"
set "SETUPDIR=%PROJECTDIR%\installer-output\%BUILD_ID%"
set "FOLIO_DIST_DIR=%DISTDIR%"
set "FOLIO_SETUP_DIR=%SETUPDIR%"
set "FOLIO_PROJECT_DIR=%PROJECTDIR%"

 echo.
echo  ==========================================================
echo   FOLIO DESKTOP BUILDER 1.4.9 — RESOURCE PATHS + EXE SMOKE TEST
echo  ==========================================================
echo   Project:  %PROJECTDIR%
echo   Build ID: %BUILD_ID%
echo   Output:   %SETUPDIR%
echo.

rem Preflight source checks prevent PyInstaller's opaque missing-file errors.
for %%F in (BUILDER_VERSION.txt app.py server.py index.html requirements-build.txt Folio-Setup.iss install_prerequisites.ps1 assets\Folio.ico) do (
  if not exist "%PROJECTDIR%\%%~F" (
    echo [ОШИБКА] Не найден обязательный исходный файл: %%~F
    goto :source_error
  )
)
if not exist "%PROJECTDIR%\assets" mkdir "%PROJECTDIR%\assets"
if not exist "%PROJECTDIR%\redist" mkdir "%PROJECTDIR%\redist"
if not exist "%PROJECTDIR%\build-runs" mkdir "%PROJECTDIR%\build-runs"
if not exist "%PROJECTDIR%\installer-output" mkdir "%PROJECTDIR%\installer-output"
if exist "%RUNROOT%" goto :folder_error
mkdir "%RUNROOT%" 2>nul
if errorlevel 1 goto :folder_error
mkdir "%DISTDIR%" 2>nul
mkdir "%WORKDIR%" 2>nul
mkdir "%SPECDIR%" 2>nul
mkdir "%SETUPDIR%" 2>nul
if not exist "%DISTDIR%" goto :folder_error
if not exist "%WORKDIR%" goto :folder_error
if not exist "%SPECDIR%" goto :folder_error
if not exist "%SETUPDIR%" goto :folder_error

rem Download optional page-flip runtime and its license into the project assets.
for %%I in ("%PAGEFLIP%") do if exist "%PAGEFLIP%" if %%~zI LSS 20000 del /q "%PAGEFLIP%"
if not exist "%PAGEFLIP%" (
  echo [0/8] Загружаю StPageFlip 2.0.7...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://cdn.jsdelivr.net/npm/page-flip@2.0.7/dist/js/page-flip.browser.js' -OutFile '%PAGEFLIP%.download'; if ((Get-Item '%PAGEFLIP%.download').Length -lt 20000) { throw 'Downloaded page-flip file is unexpectedly small.' }; Move-Item -Force '%PAGEFLIP%.download' '%PAGEFLIP%'"
  if errorlevel 1 goto :pageflip_error
)
for %%I in ("%PAGEFLIP%") do if %%~zI LSS 20000 goto :pageflip_error
for %%I in ("%PAGEFLIPLICENSE%") do if exist "%PAGEFLIPLICENSE%" if %%~zI LSS 300 del /q "%PAGEFLIPLICENSE%"
if not exist "%PAGEFLIPLICENSE%" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/Nodlik/StPageFlip/master/LICENSE' -OutFile '%PAGEFLIPLICENSE%.download'; if ((Get-Item '%PAGEFLIPLICENSE%.download').Length -lt 300) { throw 'Downloaded license is unexpectedly small.' }; Move-Item -Force '%PAGEFLIPLICENSE%.download' '%PAGEFLIPLICENSE%'"
  if errorlevel 1 goto :pageflip_error
)
if not exist "%PAGEFLIPLICENSE%" goto :pageflip_error

rem Required redistributables are staged locally and included in the installer.
for %%I in ("%PYINSTALLER%") do if exist "%PYINSTALLER%" if %%~zI LSS 10000000 del /q "%PYINSTALLER%"
if not exist "%PYINSTALLER%" (
  echo [1/8] Скачиваю официальный Python %PYVER%...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe' -OutFile '%PYINSTALLER%.download'; if ((Get-Item '%PYINSTALLER%.download').Length -lt 10000000) { throw 'Python installer download is incomplete.' }; Move-Item -Force '%PYINSTALLER%.download' '%PYINSTALLER%'"
  if errorlevel 1 goto :download_error
)
for %%I in ("%PYINSTALLER%") do if %%~zI LSS 10000000 goto :download_error

for %%I in ("%WEBVIEWINSTALLER%") do if exist "%WEBVIEWINSTALLER%" if %%~zI LSS 100000 del /q "%WEBVIEWINSTALLER%"
if not exist "%WEBVIEWINSTALLER%" (
  echo [2/8] Скачиваю WebView2 Runtime installer...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile '%WEBVIEWINSTALLER%.download'; if ((Get-Item '%WEBVIEWINSTALLER%.download').Length -lt 100000) { throw 'WebView2 installer download is incomplete.' }; Move-Item -Force '%WEBVIEWINSTALLER%.download' '%WEBVIEWINSTALLER%'"
  if errorlevel 1 goto :download_error
)
for %%I in ("%WEBVIEWINSTALLER%") do if %%~zI LSS 100000 goto :download_error

for %%I in ("%VCINSTALLER%") do if exist "%VCINSTALLER%" if %%~zI LSS 1000000 del /q "%VCINSTALLER%"
if not exist "%VCINSTALLER%" (
  echo [3/8] Скачиваю Microsoft Visual C++ Runtime...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile '%VCINSTALLER%.download'; if ((Get-Item '%VCINSTALLER%.download').Length -lt 1000000) { throw 'VC++ installer download is incomplete.' }; Move-Item -Force '%VCINSTALLER%.download' '%VCINSTALLER%'"
  if errorlevel 1 goto :download_error
)
for %%I in ("%VCINSTALLER%") do if %%~zI LSS 1000000 goto :download_error

if exist "%BUILDPY%" (
  "%BUILDPY%" -c "import sys,struct; assert sys.version_info[:2] == (3,13) and struct.calcsize('P') == 8" >nul 2>nul
  if errorlevel 1 (
    echo [ОШИБКА] Найдено повреждённое .builder-python. Переименуй или удали только эту папку и повтори запуск.
    goto :python_error
  )
)
if not exist "%BUILDPY%" (
  echo [4/8] Устанавливаю изолированный Python для сборки...
  "%PYINSTALLER%" /quiet InstallAllUsers=0 TargetDir="%PYDIR%" PrependPath=0 Include_launcher=0 Include_test=0 Include_pip=1 Include_tcltk=0 Include_doc=0 Include_dev=0 Shortcuts=0
  if errorlevel 1 goto :python_error
)
if not exist "%BUILDPY%" goto :python_error
"%BUILDPY%" -c "import sys,struct; assert sys.version_info[:2] == (3,13) and struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 goto :python_error

if not exist "%VENV%" (
  echo [5/8] Создаю изолированное окружение сборки...
  "%BUILDPY%" -m venv "%BUILDENV%"
  if errorlevel 1 goto :python_error
)
"%VENV%" -c "import sys; assert sys.version_info[:2] == (3,13)" >nul 2>nul
if errorlevel 1 goto :python_error

echo [6/8] Проверяю и устанавливаю зависимости...
"%VENV%" -m pip install --upgrade pip
if errorlevel 1 goto :pip_error
"%VENV%" -m pip install --retries 4 --timeout 60 -r "%PROJECTDIR%\requirements-build.txt"
if errorlevel 1 goto :pip_error
"%VENV%" -m pip check
if errorlevel 1 goto :pip_error
"%VENV%" -c "import PyInstaller, webview, psutil, numpy, av, sherpa_onnx; print('Build imports: OK')"
if errorlevel 1 goto :pip_error

rem IMPORTANT: --specpath relocates the generated .spec file. Every resource
rem path must therefore be absolute; relative --add-data paths are resolved
rem against the .spec directory and used to break at spec\index.html previously.
echo [7/8] Собираю Folio.exe в уникальную папку...
"%VENV%" -m PyInstaller --noconfirm --clean --onedir --contents-directory _internal --windowed --name Folio --icon "%PROJECTDIR%\assets\Folio.ico" --distpath "%DISTDIR%" --workpath "%WORKDIR%" --specpath "%SPECDIR%" --paths "%PROJECTDIR%" --add-data "%PROJECTDIR%\index.html;." --add-data "%PROJECTDIR%\assets\page-flip.browser.js;assets" --add-data "%PROJECTDIR%\assets\PAGE_FLIP_LICENSE.txt;assets" --collect-all webview --collect-all clr_loader --collect-all pythonnet --collect-all psutil --collect-all numpy --collect-all av --collect-all sherpa_onnx --hidden-import webview.platforms.edgechromium --hidden-import webview.platforms.winforms --hidden-import clr --hidden-import pythonnet --hidden-import sherpa_onnx --hidden-import av --hidden-import numpy --exclude-module webview.platforms.android --exclude-module numpy.f2py.tests --exclude-module pytest "%PROJECTDIR%\app.py"
if errorlevel 1 goto :build_error
if not exist "%DISTDIR%\Folio\Folio.exe" goto :build_error
if not exist "%DISTDIR%\Folio\_internal" (
  echo [ОШИБКА] PyInstaller создал Folio.exe, но не создал папку _internal.
  goto :build_error
)
if not exist "%DISTDIR%\Folio\_internal\index.html" goto :bundle_asset_error
if not exist "%DISTDIR%\Folio\_internal\assets\page-flip.browser.js" goto :bundle_asset_error
if not exist "%DISTDIR%\Folio\_internal\assets\PAGE_FLIP_LICENSE.txt" goto :bundle_asset_error

echo [7.5/8] Проверяю встроенный Python и DLL внутри собранного Folio.exe...
"%DISTDIR%\Folio\Folio.exe" --diagnose
if errorlevel 1 goto :bundle_runtime_error

rem Locate Inno Setup (already installed or install it with winget).
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do set "ISCC=%%I"
if not exist "%ISCC%" (
  where winget >nul 2>nul
  if errorlevel 1 (
    echo [ОШИБКА] Не найден Inno Setup 6 и winget. Установи Inno Setup 6, затем повтори запуск.
    goto :inno_error
  )
  echo [8/8] Устанавливаю Inno Setup 6 через winget...
  winget install --id JRSoftware.InnoSetup --exact --silent --accept-package-agreements --accept-source-agreements
  if errorlevel 1 goto :inno_error
  set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
  if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)
if not exist "%ISCC%" goto :inno_error

 echo.
echo [8/8] Создаю Folio-Setup.exe...
"%ISCC%" /Qp "%PROJECTDIR%\Folio-Setup.iss"
if errorlevel 1 goto :setup_error
if not exist "%SETUPDIR%\Folio-Setup.exe" goto :setup_error

>"%RUNROOT%\build-info.txt" echo Folio builder 1.4.9
>>"%RUNROOT%\build-info.txt" echo Build ID: %BUILD_ID%
>>"%RUNROOT%\build-info.txt" echo Project: %PROJECTDIR%
>>"%RUNROOT%\build-info.txt" echo Distribution: %DISTDIR%\Folio
>>"%RUNROOT%\build-info.txt" echo Installer: %SETUPDIR%\Folio-Setup.exe
>>"%RUNROOT%\build-info.txt" echo Resource paths passed to PyInstaller are absolute.

echo.
echo  ==========================================================
echo   ГОТОВО! УСТАНОВЩИК СОЗДАН:
echo   %SETUPDIR%\Folio-Setup.exe
echo  ==========================================================
echo.
echo Старые сборки не удалялись. Пользовательские данные не затрагивались.
echo Для диагностики сохранён файл: %RUNROOT%\build-info.txt
echo.
pause
exit /b 0

:root_error
echo [ОШИБКА] Не удалось перейти в папку сборщика. Не запускай BAT из архива — сначала распакуй весь архив.
goto :fail
:version_error
echo.
echo [ОШИБКА] Версия файлов сборщика не совпадает. Распакуй весь архив Builder Fix 1.4.9 в чистую папку.
goto :fail
:source_error
echo.
echo [ОШИБКА] Не найден обязательный исходный файл. Проверь, что распакован ВЕСЬ архив Folio-Desktop, а не только BAT-файл.
echo Проверь обязательные файлы в корне проекта: app.py, server.py, index.html, requirements-build.txt, Folio-Setup.iss, install_prerequisites.ps1 и assets\Folio.ico.
goto :fail
:pageflip_error
echo.
echo [ОШИБКА] StPageFlip или его лицензия отсутствуют / скачались не полностью. Проверь интернет, затем удали только assets\*.download и повтори запуск.
goto :fail
:download_error
echo.
echo [ОШИБКА] Компонент отсутствует или скачан не полностью. Проверь интернет/VPN/прокси и файлы в папке redist.
echo Если файл повреждён, удали только соответствующий *.download или файл компонента и повтори запуск.
goto :fail
:python_error
echo.
echo [ОШИБКА] Встроенный Python сборщика не прошёл проверку. Проверь, не заблокировал ли антивирус файлы .builder-python.
echo После закрытия сборщика переименуй .builder-python в .builder-python.old и повтори запуск.
goto :fail
:pip_error
echo.
echo [ОШИБКА] Не удалось подготовить Python-зависимости. Проверь интернет, прокси и requirements-build.txt.
echo Подробный вывод pip находится выше. Окружение .build-env можно пересоздать, переименовав его после закрытия процессов.
goto :fail
:bundle_asset_error
echo.
echo [ОШИБКА] EXE собран, но обязательные ресурсы не попали в _internal.
echo Ожидаемые файлы: index.html, assets\page-flip.browser.js, assets\PAGE_FLIP_LICENSE.txt.
echo Проверь абсолютные --add-data аргументы и каталог spec текущей сборки.
goto :fail
:bundle_runtime_error
echo.
echo [ОШИБКА] Собранный Folio.exe не прошёл встроенную проверку Python/DLL/модулей.
echo Отчёт, если он создался: %LOCALAPPDATA%\Folio\data\logs\build-smoke.json
echo Проверь блокировку DLL антивирусом и полный отчёт проверки.
goto :fail
:build_error
echo.
echo [ОШИБКА] PyInstaller не завершил сборку Folio.
echo Build ID: %BUILD_ID%
echo Spec: %SPECDIR%\Folio.spec
echo Work: %WORKDIR%
echo Dist: %DISTDIR%
echo Сначала проверь наличие index.html, assets и свободное место на диске.
echo Старые сборки не удалялись.
goto :fail
:inno_error
echo.
echo [ОШИБКА] Не удалось найти или установить Inno Setup 6. Установи Inno Setup 6 и повтори запуск.
goto :fail
:setup_error
echo.
echo [ОШИБКА] Не удалось создать Folio-Setup.exe. Проверь пути в Folio-Setup.iss и права на installer-output.
echo Дистрибутив приложения уже собран здесь: %DISTDIR%\Folio\Folio.exe
goto :fail
:folder_error
echo.
echo [ОШИБКА] Не удалось создать уникальную папку сборки. Проверь права на запись и не запускай сборщик из ZIP.
goto :fail
:fail
echo.
pause
exit /b 1
