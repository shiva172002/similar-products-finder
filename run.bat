@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating an isolated Python environment...
    python -m venv .venv || py -3 -m venv .venv || goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys; sys.exit(sys.version_info < (3,11))" || goto failed
if not exist ".venv\installed.txt" goto install
fc /b requirements.txt ".venv\installed.txt" >nul || goto install
"%PY%" -m pip check >nul || goto install
"%PY%" -c "import numpy,pandas,sklearn,fastapi,uvicorn,pydantic,pytest,httpx2" 2>nul && goto launch
:install
echo Installing dependencies...
"%PY%" -m pip install -r requirements.txt || goto failed
copy /y requirements.txt ".venv\installed.txt" >nul
:launch
"%PY%" -m tools.launch
if errorlevel 1 goto failed
exit /b 0
:failed
echo Startup failed. Check the error above and use Python 3.11 or newer.
pause
exit /b 1
