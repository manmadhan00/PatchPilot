@echo off
REM PatchPilot dashboard - one-click start on Windows (Python 3.10+)
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install -q -r requirements.txt
start "" http://127.0.0.1:8300
python -m uvicorn app.main:app --host 127.0.0.1 --port 8300
