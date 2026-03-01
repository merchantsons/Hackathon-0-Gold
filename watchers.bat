@echo off
REM AI Employee Gold Tier - Run all watchers in separate windows
REM Usage: run_all_watchers.bat        LIVE mode (uses .env)
REM        run_all_watchers.bat --dev  DEV_MODE for all (simulated)
setlocal
cd /d "%~dp0"

set "DEV_FLAG="
if /i "%~1"=="--dev" set "DEV_FLAG=--dev" & set "DEV_MODE=true"

echo Starting all watchers in separate windows...
echo Close each window or press Ctrl+C in it to stop that watcher.
echo.

start "Vault Watcher"    cmd /k "cd /d "%~dp0" && set DRY_RUN=false && python watchers\file_system_watcher.py"
start "Gmail Watcher"    cmd /k "cd /d "%~dp0" && if defined DEV_MODE set DEV_MODE=true && python watchers\gmail_watcher.py"
start "LinkedIn Watcher" cmd /k "cd /d "%~dp0" && if defined DEV_MODE set DEV_MODE=true && python watchers\linkedin_watcher.py"
start "Social Watcher"   cmd /k "cd /d "%~dp0" && if defined DEV_MODE set DEV_MODE=true && python watchers\social_media_watcher.py %DEV_FLAG%"
start "WhatsApp Watcher" cmd /k "cd /d "%~dp0" && if defined DEV_MODE set DEV_MODE=true && python watchers\whatsapp_watcher.py %DEV_FLAG%"

echo.
echo Five watcher windows started: Vault, Gmail, LinkedIn, Social, WhatsApp.
echo To run in DEV_MODE next time use: run_all_watchers.bat --dev
endlocal
