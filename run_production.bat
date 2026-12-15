@echo off
setlocal
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements-production.txt
if not exist data mkdir data
python -m waitress --host=0.0.0.0 --port=8000 wsgi:app
endlocal
