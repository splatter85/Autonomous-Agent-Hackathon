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
call "%~dp0setup\find_python.cmd" --console
if not defined AGENT_DESK_PYTHON (
  echo SETUP FAILED at step "Python": no 64-bit Python 3.12 or newer answers to `python` or `py -3` ^(a Microsoft Store stub does not count^).
  echo Next: install 64-bit Python 3.12 or newer from python.org, tick "Add python.exe to PATH", and run Setup.cmd again.
  exit /b 1
)
"%AGENT_DESK_PYTHON%" -B setup\bootstrap.py --cwd "%CALLER%" %*
exit /b %errorlevel%
