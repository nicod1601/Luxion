@echo off
cd /d "%~dp0"
py -3.14 -m venv .venv || py -m venv .venv || goto erreur
.venv\Scripts\python -m pip install -r requirements.txt || goto erreur
.venv\Scripts\python -m pip install "piper-tts>=1.9.3" || echo Voix Tom indisponible, la voix Windows sera utilisee.
.venv\Scripts\python -m pip install "faster-whisper>=1.2" && .venv\Scripts\python installer_whisper.py || echo Ecoute precise indisponible, l ecoute simple sera utilisee.
.venv\Scripts\python installer_voix.py || echo La voix n a pas pu etre installee.
.venv\Scripts\python installer_ollama.py || echo IA locale non installee, Luxion fonctionne sans.
start "" .venv\Scripts\pythonw.exe main.py
exit /b
:erreur
echo Installation impossible. Verifie que Python 3.10 ou plus est installe.
pause
