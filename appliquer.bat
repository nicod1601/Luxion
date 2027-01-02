@echo off
cd /d "%~dp0"
where git >nul 2>nul || (echo Git est introuvable. Installe Git pour Windows. & goto fin)
if not exist luxion.patch (echo luxion.patch est introuvable. Mets-le dans le dossier de Luxion, a cote de ce fichier. & goto fin)
git am --3way luxion.patch || (git am --abort & echo Non applique. Verifie que tu n'as pas de modification non envoyee. & goto fin)
echo Mise a jour appliquee. Lance installer.bat, puis Push origin.
:fin
pause
