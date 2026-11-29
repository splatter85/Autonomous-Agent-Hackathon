@echo off
rem One-step setup for Windows. Paths are relative to this file.
rem Usage: Setup.cmd [--desk PATH] [--dry-run] [--no-mailpit] [--verify]
setlocal
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo SETUP FAILED at step "Python": no python or py command found.
  echo Next: install Python 3.12 or newer and run Setup.cmd again.
  exit /b 1
)
%PY% -B setup\bootstrap.py %*
exit /b %errorlevel%
