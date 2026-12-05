@echo off
setlocal
cd /d "%~dp0"
title Seekwise

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

if not exist ".venv\installed.ok" (
  echo.
  echo  First start: setting up Seekwise. This takes a minute or two.
  echo.
  %PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" || goto nopython
  if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto nopython
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
  echo ok> ".venv\installed.ok"
)

".venv\Scripts\python.exe" run.py %*
pause
exit /b 0

:nopython
echo.
echo  Seekwise needs Python 3.10 or newer.
echo  Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH",
echo  then run start.bat again.
pause
exit /b 1

:fail
echo.
echo  Installing the packages failed. Check your internet connection and run start.bat again.
pause
exit /b 1
