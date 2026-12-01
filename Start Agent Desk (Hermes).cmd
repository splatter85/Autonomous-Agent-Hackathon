@echo off
rem Agent Desk judge setup, Hermes route: double-click this file in the repository folder.
rem It tells you what to do in Hermes (start it, choose your provider, enter your own key there), checks the
rem prerequisites, sets up the desk, starts the Viewer and says READY only once everything really runs.
rem Running it again is safe. Options: --desk PATH  --provider NAME --model MODEL  --allow-other-hermes
rem See setup\judge.py and README.md "Judge quick start".
setlocal DisableDelayedExpansion
cd /d "%~dp0"
where /q docker.exe || if exist "%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe" set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%PATH%"
where /q hermes.exe || if exist "%LOCALAPPDATA%\hermes\bin\hermes.exe" set "PATH=%LOCALAPPDATA%\hermes\bin;%PATH%"
title Agent Desk
if "%~1"=="" goto guided
if /I "%~1"=="--check-guided-runtime" goto probe
call "%~dp0setup\find_python.cmd" --console
if not defined AGENT_DESK_PYTHON (
  echo NOT READY at "Python": no 64-bit Python 3.12 or newer answers to `python` or `py -3` ^(a Microsoft Store stub does not count^).
  echo NEXT STEP: install 64-bit Python 3.12 or newer from python.org, tick "Add python.exe to PATH", then double-click this file again.
  echo.
  pause
  exit /b 1
)
"%AGENT_DESK_PYTHON%" -B setup\judge.py %*
set "CODE=%errorlevel%"
echo.
pause
exit /b %CODE%

:guided
call "%~dp0Start Agent Desk Setup.cmd" --hermes
exit /b %errorlevel%
:probe
call "%~dp0Start Agent Desk Setup.cmd" --check-guided-runtime
exit /b %errorlevel%
