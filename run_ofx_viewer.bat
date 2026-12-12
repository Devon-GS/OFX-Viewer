@echo off
setlocal

set "SCRIPT=%~dp0ofx_viewer.py"

if not exist "%SCRIPT%" (
    echo Error: Could not find "%SCRIPT%"
    pause
    exit /b 1
)

rem Prefer pyw / pythonw so no black console window stays open behind the app
where pyw >nul 2>&1
if %errorlevel%==0 (
    if "%~1"=="" (
        start "" pyw "%SCRIPT%"
    ) else (
        start "" pyw "%SCRIPT%" "%~1"
    )
    exit /b 0
)

where pythonw >nul 2>&1
if %errorlevel%==0 (
    if "%~1"=="" (
        start "" pythonw "%SCRIPT%"
    ) else (
        start "" pythonw "%SCRIPT%" "%~1"
    )
    exit /b 0
)

rem Fallback to standard python (keeps console visible if an error occurs)
where python >nul 2>&1
if %errorlevel%==0 (
    if "%~1"=="" (
        python "%SCRIPT%"
    ) else (
        python "%SCRIPT%" "%~1"
    )
    if errorlevel 1 pause
    exit /b %errorlevel%
)

echo Error: Python was not found. Please install Python 3.10+ from https://www.python.org/
pause
exit /b 1