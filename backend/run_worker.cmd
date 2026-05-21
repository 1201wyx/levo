@echo off
setlocal
cd /d "%~dp0"
call conda activate graduationDesign
python worker.py
