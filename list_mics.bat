@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Virtual env missing. Run run.bat once first.
  exit /b 1
)
.venv\Scripts\python.exe list_mics.py
