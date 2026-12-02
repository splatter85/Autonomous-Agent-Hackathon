@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
call "%~dp0setup\find_python.cmd"
if not defined AGENT_DESK_PYTHON (
  echo This copy needs 64-bit Python 3.12 or newer with Tcl/Tk. Open Start Agent Desk Setup.cmd for guided help.
  pause
  exit /b 1
)
start "" "%AGENT_DESK_PYTHON%" -B "%~dp0setup\desk_modes.py"
exit /b %errorlevel%
