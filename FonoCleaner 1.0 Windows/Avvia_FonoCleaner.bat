@echo off
REM ============================================================
REM  Avvia_FonoCleaner.bat - prova l'app SENZA compilarla.
REM  Richiede Python 3 installato. Utile per testare prima di
REM  creare il .exe con compila.bat.
REM ============================================================
setlocal
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
  echo Python non trovato. Installalo da https://www.python.org/downloads/
  echo e spunta "Add Python to PATH".
  pause
  exit /b 1
)

REM mutagen serve al motore di ricampionamento
python -c "import mutagen" >nul 2>&1 || python -m pip install mutagen

start "" pythonw app.py
