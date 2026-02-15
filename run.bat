@echo off
setlocal
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  py -3 -m venv .venv
  if errorlevel 1 exit /b 1
)

set NEED_INSTALL=0
if not exist .venv\.jarvis_deps_ready set NEED_INSTALL=1

.venv\Scripts\python.exe -c "import customtkinter, numpy, sounddevice, rapidfuzz, pyttsx3, requests, speech_recognition; from faster_whisper import WhisperModel" >nul 2>&1
if errorlevel 1 set NEED_INSTALL=1

if "%NEED_INSTALL%"=="1" (
  echo Installing dependencies ^(first run only^)...
  .venv\Scripts\python.exe -m pip install --upgrade pip
  if errorlevel 1 exit /b 1

  .venv\Scripts\python.exe -m pip install customtkinter faster-whisper sounddevice numpy rapidfuzz pyttsx3 requests SpeechRecognition
  if errorlevel 1 exit /b 1

  type nul > .venv\.jarvis_deps_ready
)

set JARVIS_WHISPER_DEVICE=cpu
set JARVIS_WHISPER_COMPUTE_TYPE=int8
.venv\Scripts\python.exe main.py
