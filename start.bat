@echo off
cd /d %~dp0
py -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 5000