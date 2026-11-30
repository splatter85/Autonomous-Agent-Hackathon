@echo off
rem One-step setup for Windows. Paths are relative to this file.
rem Usage: Setup.cmd [--desk PATH] [--dry-run] [--no-mailpit] [--smtp-port N] [--desktop-shortcut] [--verify]
rem        Setup.cmd --start [--desk PATH] [--smtp-port N] [--permissions full or standard]  (one-command start)
rem Python: the first of `python` and `py -3` that is 64-bit Python 3.12 or newer. Setup installs
rem requirements.txt into that interpreter and prints it, and every later step uses the same one.
setlocal
if not "%~1"=="" goto legacy
call "%~dp0Start Agent Desk Setup.cmd"
exit /b %errorlevel%
:legacy
set "CALLER=%CD%"
cd /d "%~dp0"
set "PY="
set "CHECK=import sys; sys.exit(0 if sys.version_info >= (3, 12) and sys.maxsize > 2**32 else 1)"
python -c "%CHECK%" >nul 2>nul && set "PY=python"
if not defined PY py -3 -c "%CHECK%" >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo SETUP FAILED at step "Python": no 64-bit Python 3.12 or newer answers to `python` or `py -3` ^(a Microsoft Store stub does not count^).
  echo Next: install 64-bit Python 3.12 or newer from python.org, tick "Add python.exe to PATH", and run Setup.cmd again.
  exit /b 1
)
%PY% -B setup\bootstrap.py --cwd "%CALLER%" %*
exit /b %errorlevel%
