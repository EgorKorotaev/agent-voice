@echo off
setlocal
if exist "%~dp0dist\desktop\AgentVoice.Desktop.exe" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" -UsePrebuiltTray
) else (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
)
if errorlevel 1 (
    echo Installation failed. See the error above.
    pause
    exit /b 1
)
echo Installation complete. Open dist\desktop\AgentVoice.Desktop.exe to start Agent Voice.
exit /b 0
