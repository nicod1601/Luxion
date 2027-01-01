@echo off
cd /d "%~dp0"
py -m venv .venv || goto erreur
.venv\Scripts\python -m pip install -r requirements.txt || goto erreur
.venv\Scripts\python installer_voix.py || echo La voix n a pas pu etre installee.
start "" .venv\Scripts\pythonw.exe main.py
exit /b
:erreur
echo Installation impossible. Verifie que Python 3.10 ou plus est installe.
pause
