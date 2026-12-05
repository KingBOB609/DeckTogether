
@echo off
title DeckTogether Server
cd /d "%~dp0"

echo ========================================
echo        Starting DeckTogether
echo ========================================

REM Find Conda installation
set "CONDA_BAT="

for /f "delims=" %%I in ('where conda.bat 2^>nul') do if not defined CONDA_BAT set "CONDA_BAT=%%I"

if not defined CONDA_BAT (
    for %%I in (
        "%USERPROFILE%\anaconda3\condabin\conda.bat"
        "%USERPROFILE%\miniconda3\condabin\conda.bat"
        "%LOCALAPPDATA%\anaconda3\condabin\conda.bat"
        "%LOCALAPPDATA%\miniconda3\condabin\conda.bat"
        "%PROGRAMDATA%\anaconda3\condabin\conda.bat"
        "%PROGRAMDATA%\miniconda3\condabin\conda.bat"
    ) do if exist "%%~I" if not defined CONDA_BAT set "CONDA_BAT=%%~I"
)

if not defined CONDA_BAT (
    echo ERROR: Conda installation not found.
    echo Try launching this file from Anaconda Prompt.
    pause
    exit /b 1
)

REM Activate environment
call "%CONDA_BAT%" activate decktogether

if errorlevel 1 (
    echo ERROR: DeckTogether environment not found.
    echo Run: conda create -n decktogether python=3.12 -y
    pause
    exit /b 1
)

REM Create local configuration if missing
if not exist ".env" copy ".env.example" ".env"

REM Verify Python
python --version

REM Check dependencies
python -c "import uvicorn, fastapi" >nul 2>&1

if errorlevel 1 (
    echo Installing required packages...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Dependency installation failed.
        pause
        exit /b 1
    )
)

echo ========================================
REM Start the companion service when this checkout uses the default local agent.
python -c "from dotenv import load_dotenv; import os,sys; load_dotenv('.env'); sys.exit(os.getenv('JACK_MASTRA_GENERATE_URL','')!='' or os.getenv('MASTRA_URL','').rstrip('/') not in ('http://localhost:4111','http://127.0.0.1:4111'))"
if not errorlevel 1 call :start_agent
echo DeckTogether is starting!
echo Open http://127.0.0.1:8000
echo ========================================

python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

pause
exit /b

:start_agent
python -c "import socket; socket.create_connection(('127.0.0.1',4111),timeout=1).close()" >nul 2>&1
if not errorlevel 1 exit /b
where npm.cmd >nul 2>&1
if errorlevel 1 for /d %%D in ("%TEMP%\jack-node-runtime\node-v24.*-win-x64") do if exist "%%D\npm.cmd" set "PATH=%%D;%PATH%"
where npm.cmd >nul 2>&1
if errorlevel 1 (
    echo Ask Jack requires Node.js 24 to start its local Mastra service.
    exit /b
)
pushd agents
if not exist "node_modules\mastra\dist\index.js" call npm.cmd ci --include=dev --no-audit --no-fund
if exist "node_modules\mastra\dist\index.js" start "Ask Jack" /b cmd /c npm.cmd run dev
popd
exit /b
