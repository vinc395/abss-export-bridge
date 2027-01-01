@echo off
setlocal DisableDelayedExpansion
call "%~dp0LAUNCH.cmd" demo
exit /b %errorlevel%
