@echo off
title Registre des etudiants - Application Web3
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [*] Creation de l'environnement Python et installation de Web3.py / Flask...
    python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
if not exist ".env" copy ".env.example" ".env" >nul

echo [*] Application : http://127.0.0.1:5000  (Ganache doit etre lance)
start "" "http://127.0.0.1:5000"
".venv\Scripts\python.exe" app.py
pause
