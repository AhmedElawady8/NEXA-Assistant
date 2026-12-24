@echo off
cd /d "%~dp0"
if exist "python\python.exe" (
 "python\python.exe" -B -X utf8 run.py
 if errorlevel 1 pause
 exit /b
)
if not exist ".venv\Scripts\python.exe" (
 echo See README.md for first-time setup.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" run.py
if errorlevel 1 pause
