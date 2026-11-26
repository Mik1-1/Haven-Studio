@echo off
setlocal
cd /d "%~dp0"
title Haven Studio - Startup
set "HAVEN_HOME=%LOCALAPPDATA%\Haven Studio"
set "HAVEN_DATA=%HAVEN_HOME%\workspace"
if not exist "%HAVEN_HOME%" mkdir "%HAVEN_HOME%"
 echo ========================================
 echo           HAVEN STUDIO
 echo ========================================
if not exist "app.py" (
 echo ERROR: app.py not found. Extract the ZIP and place this BAT next to app.py.
 goto fail
)
if not exist "requirements.txt" goto fail
if exist "%HAVEN_HOME%\venv\Scripts\python.exe" goto deps
 echo Looking for Python 3...
py -3 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
if not errorlevel 1 goto usepy
python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
if not errorlevel 1 goto usepython
 echo ERROR: Python not found. Install Python 3.12 and enable Add Python to PATH.
 goto fail
:usepy
 echo Creating virtual environment with py...
py -3 -m venv "%HAVEN_HOME%\venv"
if errorlevel 1 goto fail
goto deps
:usepython
 echo Creating virtual environment with python...
python -m venv "%HAVEN_HOME%\venv"
if errorlevel 1 goto fail
:deps
 echo Checking dependencies...
"%HAVEN_HOME%\venv\Scripts\python.exe" -c "import PIL, numpy; assert tuple(map(int,PIL.__version__.split('.')[:2])) >= (11,2)" >nul 2>&1
if not errorlevel 1 goto launch
 echo Installing dependencies. Internet connection required.
"%HAVEN_HOME%\venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
:launch
"%HAVEN_HOME%\venv\Scripts\python.exe" persistent.py
if errorlevel 1 goto fail
"%HAVEN_HOME%\venv\Scripts\python.exe" -c "import app; from pathlib import Path; import sys; sys.exit(0 if Path(app.geometry_cli()).is_file() else 1)"
if not errorlevel 1 goto runhaven
 echo Optional 3D engine: CodeWalker CLI from argonz-dev on GitHub.
 echo Third-party binaries will be scanned by Defender before execution.
 choice /C YN /N /M "Install 3D engine now? [Y/N] "
 if errorlevel 2 goto runhaven
 "%HAVEN_HOME%\venv\Scripts\python.exe" -c "import app,engine_setup; print(engine_setup.install(app.HOME,app.defender_scan))"
 if errorlevel 1 echo Engine installation failed. You can retry in Haven settings.
:runhaven
 echo Starting Haven Studio...
 echo Open the URL printed below if the browser does not open.
 echo Keep this window open while using Haven Studio.
"%HAVEN_HOME%\venv\Scripts\python.exe" -u app.py
if errorlevel 1 goto fail
 echo Haven Studio stopped.
pause
exit /b 0
:fail
 echo.
 echo ERROR: Haven Studio could not start. Send a screenshot of this window.
pause
exit /b 1
