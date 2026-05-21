@echo off
setlocal
cd /d "%~dp0"
call conda activate graduationDesign
uvicorn app.main:app --host 0.0.0.0 --port 8010
