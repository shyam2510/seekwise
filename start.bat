@echo off
setlocal
cd /d "%~dp0"
title Seekwise

rem Find a working Python 3.10+ (installs differ: python, py, py -3, python3)
set "PY="
for %%C in ("python" "py" "py -3" "python3") do (
  if not defined PY (
    %%~C -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=%%~C"
  )
)
if not defined PY goto nopython

if not exist ".venv\installed.ok" (
  echo.
  echo  First start: setting up Seekwise. This takes a minute or two.
  for /f "delims=" %%V in ('%PY% --version 2^>^&1') do echo  Using %%V
  echo.
  if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto venvfail
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
  echo ok> ".venv\installed.ok"
)

".venv\Scripts\python.exe" run.py %*
pause
exit /b 0

:nopython
echo.
echo  Seekwise needs Python 3.10 or newer, and none was found.
echo  Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH",
echo  then run start.bat again.
echo  (To check what you have, open a new terminal and type:  python --version)
pause
exit /b 1

:venvfail
echo.
echo  Could not create the private Python environment in this folder.
echo  Try running start.bat again. If it keeps failing, send a screenshot of this window.
pause
exit /b 1

:fail
echo.
echo  Installing the packages failed. Check your internet connection and run start.bat again.
pause
exit /b 1
