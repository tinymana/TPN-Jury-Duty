@echo off
title Jury Duty demo
cd /d "%~dp0"
set SHOW_DEMO=1
set SHOW_SILENT=1
set PYTHONUTF8=1
start "" http://127.0.0.1:8018/studio/
python -m show.server
pause
