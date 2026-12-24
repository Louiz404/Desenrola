@echo off
title Desenrola
cd /d "%~dp0"
".venv\Scripts\python.exe" -m desenrola
if errorlevel 1 pause
