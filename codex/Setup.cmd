@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 2
rem With no arguments always enter the one guided installer in this distribution.
if "%~1"=="" (
    if exist "..\Start Agent Desk Setup.cmd" (
        call "..\Start Agent Desk Setup.cmd"
        goto done
    )
)
if not exist "..\setup\find_python.cmd" goto standalone
call "..\setup\find_python.cmd" --guided-console
if not defined AGENT_DESK_PYTHON (
    echo Reopen Start Agent Desk Setup.cmd to locate 64-bit Python 3.12 or newer.
    popd
    exit /b 2
)
"%AGENT_DESK_PYTHON%" -B -m tools.judge_setup %*
goto done
:standalone
set "PY="
py -3 -B -c "import sys; sys.exit(not (sys.version_info >= (3,11)))" >nul 2>nul && set "PY=py -3"
if not defined PY python -B -c "import sys; sys.exit(not (sys.version_info >= (3,11)))" >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python 3.11+ was not found. Run the top-level Start Agent Desk Setup.cmd.
    popd
    exit /b 2
)
%PY% -B -m tools.judge_setup %*
:done
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
