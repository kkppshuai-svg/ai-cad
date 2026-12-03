@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-aicad.ps1" %*
set "AICAD_EXIT=%ERRORLEVEL%"
if not "%AICAD_EXIT%"=="0" pause
exit /b %AICAD_EXIT%
