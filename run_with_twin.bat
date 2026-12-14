@echo off
REM run_with_twin.bat - Windows version of run_with_twin.sh: run go2_metaquest3_gyro.py against the digital twin.
REM
REM Usage:  run_with_twin.bat   (starts the twin via its twin_autostart.bat if none is running)
REM         set TWIN_DIR=C:\path\to\unitree-go2air-digital-twin   (optional)
REM         set PYTHON=C:\path\to\python.exe   (optional; default: the shared venv ..\.venv)
REM
REM How: puts the twin's twin_shim\ first on PYTHONPATH (so "import unitree_webrtc_connect" loads the
REM twin stand-in) and sets GO2_TWIN=1, which applies TWIN_PRESET in the script. Run the script
REM directly to use the real dog. PYTHONUTF8=1 keeps logs in UTF-8.
REM
REM Author: Emma L. D. Lieker, 2026-12-11, Version 1.0.0
setlocal

REM ---- MASTER VALUES -----------------------------------------------------------
set "HERE=%~dp0"
if not defined TWIN_DIR set "TWIN_DIR=%HERE%..\unitree-go2air-digital-twin"
if not defined PYTHON if exist "%HERE%..\.venv\Scripts\python.exe" set "PYTHON=%HERE%..\.venv\Scripts\python.exe"
if not defined PYTHON set "PYTHON=python"
set "SCRIPT=go2_metaquest3_gyro.py"
REM -------------------------------------------------------------------------------

if not exist "%TWIN_DIR%\twin_shim\unitree_webrtc_connect\__init__.py" goto noshim
call "%TWIN_DIR%\twin_autostart.bat"
if errorlevel 1 exit /b 1

set "GO2_TWIN=1"
set "SHIM=%TWIN_DIR%\twin_shim"
if defined PYTHONPATH set "SHIM=%SHIM%;%PYTHONPATH%"
set "PYTHONPATH=%SHIM%"
set "PYTHONUTF8=1"
cd /d "%HERE%"
"%PYTHON%" "%SCRIPT%" %*
exit /b %errorlevel%

:noshim
echo Twin shim not found in %TWIN_DIR%\twin_shim  - set TWIN_DIR=... or run setup.bat
exit /b 1
