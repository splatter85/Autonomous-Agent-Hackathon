@echo off
rem Agent Desk judge setup, Hermes route: double-click this file in the repository folder.
rem It tells you what to do in Hermes (start it, choose your provider, enter your own key there), checks the
rem prerequisites, sets up the desk, starts the Viewer and says READY only once everything really runs.
rem Running it again is safe. Options: --desk PATH  --provider NAME --model MODEL  --allow-other-hermes
rem See setup\judge.py and README.md "Judge quick start".
setlocal
cd /d "%~dp0"
where /q docker.exe || if exist "%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe" set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%PATH%"
where /q hermes.exe || if exist "%LOCALAPPDATA%\hermes\bin\hermes.exe" set "PATH=%LOCALAPPDATA%\hermes\bin;%PATH%"
where /q python.exe || if exist "%LOCALAPPDATA%\Programs\Python\Python315\python.exe" set "PATH=%LOCALAPPDATA%\Programs\Python\Python315;%PATH%"
title Agent Desk setup (Hermes)
set "PY="
set "CHECK=import sys; sys.exit(0 if sys.version_info >= (3, 12) and sys.maxsize > 2**32 else 1)"
python -c "%CHECK%" >nul 2>nul && set "PY=python"
if not defined PY py -3 -c "%CHECK%" >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo NOT READY at "Python": no 64-bit Python 3.12 or newer answers to `python` or `py -3` ^(a Microsoft Store stub does not count^).
  echo NEXT STEP: install 64-bit Python 3.12 or newer from python.org, tick "Add python.exe to PATH", then double-click this file again.
  echo.
  if "%~1"=="" (
    powershell.exe -NoProfile -STA -Command "Add-Type -AssemblyName PresentationFramework; if ([System.Windows.MessageBox]::Show('Install 64-bit Python 3.12 or newer with Tcl/Tk, then reopen Agent Desk Setup. Open the official Python downloads page?', 'Agent Desk Setup', 'YesNo') -eq 'Yes') { Start-Process 'https://www.python.org/downloads/windows/' }"
  ) else (
    pause
  )
  exit /b 1
)
if "%~1"=="" goto guided
%PY% -B setup\judge.py %*
set "CODE=%errorlevel%"
echo.
pause
exit /b %CODE%

:guided
%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
  powershell.exe -NoProfile -STA -Command "Add-Type -AssemblyName PresentationFramework; [void][System.Windows.MessageBox]::Show('This Python install is missing Tcl/Tk. Modify your Python installation to add Tcl/Tk, then reopen Agent Desk Setup.', 'Agent Desk Setup')"
  exit /b 1
)
set "PYW="
for /f "usebackq delims=" %%P in (`%PY% -c "import sys; from pathlib import Path; print(Path(sys.executable).with_name('pythonw.exe'))"`) do set "PYW=%%P"
if not defined PYW goto guided_no_launcher
if not exist "%PYW%" goto guided_no_launcher
start "" "%PYW%" -B "%~dp0setup\guided_setup.py"
exit /b %errorlevel%

:guided_no_launcher
powershell.exe -NoProfile -STA -Command "Add-Type -AssemblyName PresentationFramework; [void][System.Windows.MessageBox]::Show('Python was found, but its Windows windowed launcher is missing. Repair or reinstall 64-bit Python with Tcl/Tk, then reopen Agent Desk Setup.', 'Agent Desk Setup')"
exit /b 1
