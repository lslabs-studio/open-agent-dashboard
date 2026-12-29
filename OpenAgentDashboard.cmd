@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\pythonw.exe" (
  ".venv\Scripts\python.exe" -I -c "import cryptography, httpx, mcp, pydantic, tzdata, win32crypt" >nul 2>&1
  if not errorlevel 1 goto launch
)
set "PATH=%PATH%;%USERPROFILE%\.local\bin;%LOCALAPPDATA%\Microsoft\WinGet\Links"
where.exe uv.exe >nul 2>&1
if not errorlevel 1 goto prepare
echo OpenAgent Dashboard needs uv, a free tool that prepares Python for it.
where.exe winget.exe >nul 2>&1
if errorlevel 1 goto nouv
choice /c YN /m "Install uv now with Windows Package Manager"
if errorlevel 2 goto nouv
winget install --id astral-sh.uv --exact --source winget
where.exe uv.exe >nul 2>&1
if not errorlevel 1 goto prepare
:nouv
echo Install uv from https://docs.astral.sh/uv/ and open this file again.
pause
exit /b 1
:prepare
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
  echo Setup failed. Check the network and folder permissions. See docs/SERVER-START.md.
  pause
  exit /b 1
)
endlocal
:launch
start "" ".venv\Scripts\pythonw.exe" "%~dp0launch.py"
