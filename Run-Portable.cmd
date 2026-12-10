@echo off
REM Launcher doble-clic para PlanExecutor portable (no requiere admin).
echo [PlanExecutor] Lanzando entorno portable...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-Portable.ps1" %*
echo [PlanExecutor] Termino con codigo %ERRORLEVEL%.
