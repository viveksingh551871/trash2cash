@echo off
echo.
echo  ============================================
echo   Trash2Cash Backend — Starting Flask API
echo  ============================================
echo.
cd /d "%~dp0backend"
python -m pip install -r requirements.txt --quiet
echo.
echo  Starting server on http://localhost:5000
echo.
python app.py
pause
