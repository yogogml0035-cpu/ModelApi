@echo off
chcp 65001 >nul
echo Starting ModelApi Service...
echo.

REM Check if Python is installed
python --version >nul 2>nul
if %errorlevel% neq 0 (
    echo Error: Python not found
    echo Please install Python 3.11+
    pause
    exit /b 1
)

REM Check virtual environment
if not exist "modelapi-env\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv modelapi-env
    if %errorlevel% neq 0 (
        echo Error: Failed to create virtual environment
        pause
        exit /b 1
    )
    set NEED_INSTALL=1
) else (
    set NEED_INSTALL=0
)

REM Activate virtual environment
echo Activating virtual environment...
call modelapi-env\Scripts\activate.bat

REM Install dependencies only if needed
if "%NEED_INSTALL%"=="1" (
    echo Installing dependencies for the first time...
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo Error: Failed to install dependencies
        pause
        exit /b 1
    )
) else (
    echo Virtual environment already configured, skipping dependency installation
    echo If you need to reinstall dependencies, run: pip install -r requirements.txt
)

REM Check configuration file
if not exist ".env" (
    echo.
    echo Warning: .env configuration file not found
    echo Please copy .env.example to .env and configure parameters
    echo.
    echo Starting service with default configuration...
)

REM Start service
echo.
echo ============================================================
echo Starting ModelApi Service...
echo ============================================================
echo Service URL: http://localhost:8000
echo API Docs: http://localhost:8000/docs
echo Health Check: http://localhost:8000/health
echo ============================================================
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

pause
