@echo off
rem Tum white-box testleri calistirir (once baslat.bat ile kurulum yapilmis olmali).
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto run
echo Once baslat.bat dosyasini calistirin (kutuphaneleri kurar).
pause
exit /b 1
:run
".venv\Scripts\python.exe" -m pytest -v
pause
