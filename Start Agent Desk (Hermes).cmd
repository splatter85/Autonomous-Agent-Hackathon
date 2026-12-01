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
if /I "%~1"=="--check-guided-runtime" goto guided
where /q python.exe || if exist "%LOCALAPPDATA%\Programs\Python\Python315\python.exe" set "PATH=%LOCALAPPDATA%\Programs\Python\Python315;%PATH%"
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

:guided
rem Check Tk and the matching GUI interpreter together. Do not stop at a broken
rem PATH alias or require the user to change PATH when a conventional install works.
set "PYW="
for /f "usebackq delims=" %%P in (`python -I -B "%~dp0setup\guided_runtime.py" 2^>nul`) do if exist "%%P" set "PYW=%%P"
if not defined PYW for %%D in (Python315 Python314 Python313 Python312) do (
  if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\%%D\python.exe" (
    for /f "usebackq delims=" %%P in (`""%LOCALAPPDATA%\Programs\Python\%%D\python.exe" -I -B "%~dp0setup\guided_runtime.py" 2^>nul"`) do if exist "%%P" set "PYW=%%P"
  )
)
if not defined PYW for /f "usebackq delims=" %%P in (`py -3 -I -B "%~dp0setup\guided_runtime.py" 2^>nul`) do if exist "%%P" set "PYW=%%P"
if /I "%~1"=="--check-guided-runtime" goto report_runtime_probe
if not defined PYW goto guided_runtime_missing
start "" "%PYW%" -B "%~dp0setup\guided_setup.py"
exit /b %errorlevel%

:report_runtime_probe
if defined PYW (
  echo GUI runtime ready: 64-bit Python, Tcl/Tk, and pythonw.
  exit /b 0
)
echo GUI runtime missing: install 64-bit Python 3.12+ with Tcl/Tk and pythonw from python.org.
exit /b 1

:guided_runtime_missing
rem The blank-PC fallback assumes neither a Python installation nor an AI harness.
rem Network and clipboard actions happen only after the owner's choice in this dialog.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -STA -Command "Add-Type -AssemblyName PresentationFramework; $m='Agent Desk needs 64-bit Python 3.12 or newer with its Tcl/Tk and GUI components. Select Yes to open python.org. Select No to copy a safe Help prompt for your agent. Select Cancel to do nothing. After installing Python, reopen this same setup file.'; $a=[System.Windows.MessageBox]::Show($m,'Agent Desk | Python needed','YesNoCancel'); if ($a -eq 'Yes') { Start-Process 'https://www.python.org/downloads/windows/' } elseif ($a -eq 'No') { [System.Windows.Clipboard]::SetText('Help me finish Agent Desk Windows setup. The Agent Desk wizard cannot find 64-bit Python 3.12 or newer with Tcl/Tk and pythonw. Use the official Python Windows installer from python.org. Ask me before changing this PC, installing software, or starting any live work. Never ask for or read keys or passwords. Reopen the same Agent Desk setup after Python is ready.') }"
exit /b 1
