@echo off
rem Agent Desk judge setup, Hermes route: double-click this file in the repository folder.
rem It tells you what to do in Hermes (start it, choose your provider, enter your own key there), checks the
rem prerequisites, sets up the desk, starts the Viewer and says READY only once everything really runs.
rem Running it again is safe. Options: --desk PATH  --provider NAME --model MODEL  --allow-other-hermes
rem See setup\judge.py and README.md "Judge quick start".
setlocal
cd /d "%~dp0"
title Agent Desk setup (Hermes)
set "PY="
set "CHECK=import sys; sys.exit(0 if sys.version_info >= (3, 12) and sys.maxsize > 2**32 else 1)"
python -c "%CHECK%" >nul 2>nul && set "PY=python"
if not defined PY py -3 -c "%CHECK%" >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo NOT READY at "Python": no 64-bit Python 3.12 or newer answers to `python` or `py -3` ^(a Microsoft Store stub does not count^).
  echo NEXT STEP: install 64-bit Python 3.12 or newer from python.org, tick "Add python.exe to PATH", then double-click this file again.
  echo.
  pause
  exit /b 1
)
%PY% -B setup\judge.py %*
set "CODE=%errorlevel%"
echo.
pause
exit /b %CODE%
