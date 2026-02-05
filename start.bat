@echo off
echo ===================================
echo   Guild Wars 2 Discord Bot
echo ===================================
echo.

REM Check if config.json exists
if not exist "config.json" (
    echo ERROR: config.json not found!
    echo Please create config.json from the template and add your bot token.
    pause
    exit /b 1
)

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed!
    echo Please install Python 3.9 or higher.
    pause
    exit /b 1
)

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install/update dependencies
echo Installing dependencies...
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet

REM Run the bot
echo.
echo Starting bot...
echo Press Ctrl+C to stop
echo.

python bot.py

pause
