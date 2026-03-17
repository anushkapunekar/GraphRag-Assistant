@echo off
echo Starting GraphRAG Assistant (Simple Version)...
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate

REM Check if requirements are installed
echo Checking dependencies...
python -c "import fastapi" 2>nul
if errorlevel 1 (
    echo Installing simple dependencies...
    pip install fastapi uvicorn aiohttp spacy numpy pydantic python-dotenv
    python -m spacy download en_core_web_sm
)

REM Create data directory
if not exist "data" mkdir data
if not exist "data\documents" mkdir data\documents

REM Start the simple backend
echo.
echo Starting backend server...
echo API will be available at: http://localhost:8000
echo API docs at: http://localhost:8000/docs
echo.
echo Press Ctrl+C to stop the server
echo.

cd backend
python app\simple_main.py

pause
