@echo off
echo Starting GraphRAG Assistant (Lightweight)...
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
    echo Installing dependencies...
    pip install fastapi uvicorn aiohttp sentence-transformers spacy numpy pydantic
    python -m spacy download en_core_web_sm
)

REM Create data directory
if not exist "data" mkdir data
if not exist "data\documents" mkdir data\documents

REM Start the backend
echo.
echo Starting backend server...
echo API will be available at: http://localhost:8000
echo API docs at: http://localhost:8000/docs
echo.
echo Press Ctrl+C to stop the server
echo.

cd backend
python app\lightweight_main.py

pause
