@echo off
setlocal DisableDelayedExpansion
echo This opens your private local report workspace. It does not connect to ABSS.
choice /C YN /N /M "Open private workspace? Y or N: "
if not errorlevel 1 exit /b 0
if errorlevel 2 exit /b 0
call "%~dp0LAUNCH.cmd" private
exit /b %errorlevel%
