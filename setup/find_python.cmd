@echo off
setlocal DisableDelayedExpansion
set "found="
set "mode=%~1"
set "probe=%~dp0guided_runtime.py"
set "scratch=%TEMP%\AgentDeskProbe-%RANDOM%-%RANDOM%-%RANDOM%"
md "%scratch%" 2>nul
if errorlevel 1 goto done
set "receipt=%scratch%\runtime.txt"
if exist "%LOCALAPPDATA%\Agentware\AgentDeskPrerequisites\Python314\python.exe" call :probe "%LOCALAPPDATA%\Agentware\AgentDeskPrerequisites\Python314\python.exe"
if not defined found call :probe python
if not defined found for %%D in (Python315 Python314 Python313 Python312) do (
  if not defined found if exist "%LOCALAPPDATA%\Programs\Python\%%D\python.exe" call :probe "%LOCALAPPDATA%\Programs\Python\%%D\python.exe"
)
if not defined found call :probe py -3
if exist "%receipt%" del "%receipt%"
rd "%scratch%" 2>nul

:done
endlocal & set "AGENT_DESK_PYTHON=%found%"
exit /b

:probe
rem Do not put the extraction path through FOR /F's extra cmd.exe parse.
"%~1" %~2 -I -B "%probe%" %mode% >"%receipt%" 2>nul
if errorlevel 1 exit /b 0
set /p "found="<"%receipt%"
if defined found if not exist "%found%" set "found="
exit /b 0
