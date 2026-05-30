@echo off
chcp 65001 >nul
echo.
echo ══════════════════════════════════════════════
echo ║  Setup — Génération du browser.json        ║
echo ══════════════════════════════════════════════
echo.

:: Vérifie que Python est installé
python --version >nul 2>&1
if errorlevel 1 (
    echo  Python n'est pas installé ou pas dans le PATH.
    echo    Installe Python depuis https://python.org
    pause
    exit /b 1
)

:: Installe les dépendances si nécessaire
echo [1/3] Installation des dépendances Python...
pip install playwright --quiet
if errorlevel 1 (
    echo  Erreur lors de l'installation de playwright.
    pause
    exit /b 1
)

echo [2/3] Installation de Chromium...
playwright install chromium
if errorlevel 1 (
    echo  Erreur lors de l'installation de Chromium.
    pause
    exit /b 1
)

echo [3/3] Lancement du setup...
echo.
python setup_windows.py

if errorlevel 1 (
    echo.
    echo  Le setup a échoué. Consulte les logs ci-dessus.
    pause
    exit /b 1
)

echo.
echo    browser.json généré avec succès dans data\input\
echo    Tu peux maintenant lancer l'import :
echo    docker compose run --rm importer
echo.
pause
