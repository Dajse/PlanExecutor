@echo off
REM Launcher doble-clic para PlanExecutor portable (no requiere admin).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-Portable.ps1" %*
