@echo off
rem Drag media files onto this .bat (or its desktop shortcut) to transcribe them.
rem Result is saved next to the file and opened in Notepad.
title Transcripter
if "%~1"=="" (
  echo Drag audio or video files onto this shortcut.
  pause
  exit /b 1
)
call transcripter %* --open
if errorlevel 1 (
  echo.
  echo Something went wrong, see messages above.
  pause
)
