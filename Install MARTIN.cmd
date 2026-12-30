@echo off
rem Double-click me. Everything happens in install.ps1, which says first what it will do.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
pause
