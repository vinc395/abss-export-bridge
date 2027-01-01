@echo off
setlocal DisableDelayedExpansion
if "%~1"=="demo" goto demo
if "%~1"=="private" goto private
if "%~1"=="abss" goto abss
echo Open START.cmd to choose your workspace.
pause
exit /b 2
:abss
set "BRIDGE_MODE=abss menu"
goto detect
:demo
set "BRIDGE_MODE=gui --demo"
goto detect
:private
set "BRIDGE_MODE=gui"
:detect
if not exist "%~dp0bridge.py" goto missing
if not exist "%~dp0bridge\ui\index.html" goto missing
if not exist "%~dp0bridge\ui\app.js" goto missing
if not exist "%~dp0bridge\ui\app.css" goto missing
if not exist "%~dp0bridge\cli.py" goto missing
if not exist "%~dp0bridge\gui.py" goto missing
if not exist "%~dp0examples\ar.control.json" goto missing
if not exist "%~dp0examples\pnl.control.json" goto missing
py -3 -I -c "import sys;raise SystemExit(int(sys.version_info < (3,11)))" >nul 2>nul
if not errorlevel 1 goto launchpy
python -I -c "import sys;raise SystemExit(int(sys.version_info < (3,11)))" >nul 2>nul
if not errorlevel 1 goto launchpython
rem uv keeps its Python builds off PATH, so ask it. This only looks; it downloads nothing.
set "UV_PY="
for /f "delims=" %%P in ('uv python find --no-project --no-python-downloads ">=3.11" 2^>nul') do set "UV_PY=%%P"
if defined UV_PY goto launchuv
echo.
echo Python 3.11 or newer was not found. Use an approved Python installation.
echo Then reopen START.cmd. No pip packages or admin rights are required by the bridge.
pause
exit /b 2
:launchpy
py -3 -I "%~dp0bridge.py" %BRIDGE_MODE%
goto done
:launchpython
python -I "%~dp0bridge.py" %BRIDGE_MODE%
goto done
:launchuv
"%UV_PY%" -I "%~dp0bridge.py" %BRIDGE_MODE%
:done
set "RESULT=%errorlevel%"
if "%RESULT%"=="0" exit /b 0
echo.
echo The bridge stopped. Read the message above, or see START-HERE.html.
pause
exit /b %RESULT%
:missing
echo The extracted application is incomplete. Extract the whole ZIP into a new local folder.
pause
exit /b 2
