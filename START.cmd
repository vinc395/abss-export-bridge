@echo off
setlocal DisableDelayedExpansion
echo.
echo ABSS Export Bridge 0.2
echo.
echo [D] Open the safe fictional demo (recommended first)
echo [W] Open a private export workspace (only if ready)
echo [Q] Exit
choice /C DWQ /N /M "Choose D, W or Q: "
if not errorlevel 1 exit /b 0
if errorlevel 3 exit /b 0
if errorlevel 2 goto private
call "%~dp0LAUNCH.cmd" demo
exit /b %errorlevel%
:private
call "%~dp0LAUNCH.cmd" private
exit /b %errorlevel%
