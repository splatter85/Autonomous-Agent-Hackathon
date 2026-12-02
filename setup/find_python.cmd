@echo off
setlocal DisableDelayedExpansion
set "found="
set "mode=%~1"
set "probe=%~dp0guided_runtime.py"
if exist "%LOCALAPPDATA%\Agentware\AgentDeskPrerequisites\Python314\python.exe" call :probe "%LOCALAPPDATA%\Agentware\AgentDeskPrerequisites\Python314\python.exe"
if not defined found call :probe python
if not defined found for %%D in (Python315 Python314 Python313 Python312) do (
  if not defined found if exist "%LOCALAPPDATA%\Programs\Python\%%D\python.exe" call :probe "%LOCALAPPDATA%\Programs\Python\%%D\python.exe"
)
if not defined found call :probe py -3
endlocal & set "AGENT_DESK_PYTHON=%found%"
exit /b

:probe
for /f "usebackq delims=" %%P in (`""%~1" %~2 -I -B "%probe%" %mode%" 2^>nul`) do if exist "%%P" set "found=%%P"
exit /b
