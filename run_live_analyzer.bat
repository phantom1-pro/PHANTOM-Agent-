@echo off
cd /d "%~dp0"
python aviator_live_analyzer.py
if errorlevel 1 pause
