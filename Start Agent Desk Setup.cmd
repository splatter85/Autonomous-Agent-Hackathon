@echo off
setlocal
set "AGENT_DESK_SETUP_MODE=choose"
call "%~dp0Start Agent Desk (Hermes).cmd"
exit /b %errorlevel%
