@echo off
setlocal DisableDelayedExpansion
set "AGENT_DESK_SETUP_MODE=hermes"
if /I not "%~1"=="--hermes" if exist "%~dp0codex\Setup.cmd" set "AGENT_DESK_SETUP_MODE=choose"
cd /d "%~dp0" || exit /b 1
if exist "Agent Desk Setup.exe" goto native
call "setup\find_python.cmd"
if /I "%~1"=="--check-guided-runtime" goto report_runtime_probe
if not defined AGENT_DESK_PYTHON goto guided_runtime_missing
start "" "%AGENT_DESK_PYTHON%" -B "%~dp0setup\guided_setup.py"
exit /b %errorlevel%

:report_runtime_probe
if defined AGENT_DESK_PYTHON (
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

:native
if /I "%~1"=="--check-guided-runtime" goto native_check
if /I "%~1"=="--hermes" goto native_hermes
start "" "%~dp0Agent Desk Setup.exe"
exit /b %errorlevel%

:native_hermes
start "" "%~dp0Agent Desk Setup.exe" --hermes
exit /b %errorlevel%

:native_check
set "AGENT_DESK_PYTHON="
start "" /b /wait "%~dp0Agent Desk Setup.exe" --check-guided-runtime
if errorlevel 1 goto report_runtime_probe
echo GUI runtime ready: 64-bit Python, Tcl/Tk, and pythonw.
exit /b 0
