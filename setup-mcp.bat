@echo off
setlocal
cd /d "%~dp0"
title Seekwise MCP setup

rem Find a working Python 3.10+ (installs differ: python, py, py -3, python3)
set "PY="
for %%C in ("python" "py" "py -3" "python3") do (
  if not defined PY (
    %%~C -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=%%~C"
  )
)
if not defined PY goto nopython

if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto fail
if not exist ".venv\mcp.ok" (
  echo.
  echo  Installing what the MCP version needs. This takes a minute.
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements-mcp.txt || goto fail
  echo ok> ".venv\mcp.ok"
  echo ok> ".venv\installed.ok"
)

echo.
".venv\Scripts\python.exe" run_mcp.py --check || goto checkfail

echo.
echo  Seekwise can add itself to Claude Desktop now. Your current Claude settings are backed up first.
choice /c YN /m " Add Seekwise to Claude Desktop"
if errorlevel 2 (
  ".venv\Scripts\python.exe" mcp_setup.py
) else (
  ".venv\Scripts\python.exe" mcp_setup.py --install
)
pause
exit /b 0

:nopython
echo.
echo  Seekwise needs Python 3.10 or newer, and none was found.
echo  Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this again.
pause
exit /b 1

:checkfail
echo.
echo  The Seekwise MCP server could not start. Send a screenshot of this window.
pause
exit /b 1

:fail
echo.
echo  Setting up failed. Check your internet connection and run setup-mcp.bat again.
pause
exit /b 1
