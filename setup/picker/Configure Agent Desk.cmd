@echo off
setlocal
title Agent Desk role settings
set "PSHOST=powershell.exe"
where.exe pwsh.exe >nul 2>nul && set "PSHOST=pwsh.exe"
%PSHOST% -NoLogo -NoProfile -STA -File "%~dp0Configure-AgentDeskRoles.ps1" %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" if not "%RESULT%"=="2" echo If your Windows script policy blocks this configurator, use the existing Hermes launch command. See setup\picker\README.md.
echo.
pause
exit /b %RESULT%
