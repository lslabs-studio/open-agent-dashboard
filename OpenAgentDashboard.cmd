@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\pythonw.exe" (
  ".venv\Scripts\python.exe" -I -c "import cryptography, httpx, tzdata" >nul 2>&1
  if not errorlevel 1 goto launch
)
where.exe uv.exe >nul 2>&1
if errorlevel 1 (
  echo OpenAgent Dashboard needs uv on first launch. See START-HERE.md.
  pause
  exit /b 1
)
echo Preparing OpenAgent Dashboard...
uv.exe sync --frozen
if not errorlevel 1 goto launch
echo Retrying with temporary files in this folder...
setlocal
set "TEMP=%~dp0"
set "TMP=%~dp0"
set "UV_CACHE_DIR="
uv.exe sync --frozen --no-cache
if errorlevel 1 (
  echo Setup failed. Check the network and folder permissions. See START-HERE.md.
  pause
  exit /b 1
)
endlocal
:launch
start "" ".venv\Scripts\pythonw.exe" "%~dp0launch.py"
