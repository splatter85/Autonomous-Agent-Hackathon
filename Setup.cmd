@echo off
rem One-step setup for Windows. Paths are relative to this file.
rem Usage: Setup.cmd [--desk PATH] [--dry-run] [--no-mailpit] [--verify]
setlocal
set "CALLER=%CD%"
cd /d "%~dp0"
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY (
  echo SETUP FAILED at step "Python": no working python or py command was found ^(a Microsoft Store stub or a py launcher without Python does not count^).
  echo Next: install Python 3.12 or newer from python.org and run Setup.cmd again.
  exit /b 1
)
%PY% -B setup\bootstrap.py --cwd "%CALLER%" %*
exit /b %errorlevel%
