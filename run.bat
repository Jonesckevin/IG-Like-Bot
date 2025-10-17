@echo off
echo Starting Instagram Bot Qt GUI...
call .venv\Scripts\activate.bat
python -B app/main.py
deactivate