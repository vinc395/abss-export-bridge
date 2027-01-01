@echo off
setlocal DisableDelayedExpansion
call "%~dp0LAUNCH.cmd" abss
exit /b %errorlevel%
