@echo off
REM start-chrome.bat — launch Chrome for automation
REM Uses a separate profile to comply with Chrome 136+ security requirements

SET CDP_PORT=9222
REM Read CDP_PORT from .env if it exists
IF EXIST ".env" (
    FOR /F "tokens=1,2 delims==" %%A IN (.env) DO (
        IF "%%A"=="CDP_PORT" SET CDP_PORT=%%B
    )
)

SET CHROME_EXE="C:\Program Files\Google\Chrome\Application\chrome.exe"
SET USER_DATA_DIR=%USERPROFILE%\ChromeDebugProfile

echo Starting Chrome on debug port %CDP_PORT% ...
start "" %CHROME_EXE% ^
    --remote-debugging-port=%CDP_PORT% ^
    --user-data-dir="%USER_DATA_DIR%" ^
    --no-first-run ^
    --no-default-browser-check ^
    "https://claude.ai/new?incognito" ^
    "https://labs.google/fx/tools/flow"

echo Chrome launched. Open the dashboard when both tabs have loaded.
