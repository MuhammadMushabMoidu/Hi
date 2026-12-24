@echo off
setlocal
cd /d "%~dp0"
if not exist "setup_hi.py" (
  echo Extract the entire ZIP first, then run Start.cmd from the extracted folder.
  pause
  exit /b 1
)
py -3 -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto launcher
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto interpreter
echo Install 64-bit Python 3.12 or newer from python.org, then run Start.cmd again.
pause
exit /b 1
:launcher
py -3 setup_hi.py %*
goto done
:interpreter
python setup_hi.py %*
:done
if errorlevel 1 echo Startup failed. Check the message above.
pause
