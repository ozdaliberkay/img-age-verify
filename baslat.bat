@echo off
rem ---------------------------------------------------------------------------
rem  Görsel Doğrulama & Analiz Platformu - Windows başlatıcı
rem  Çift tıklayın. İlk çalıştırmada proje klasöründe .venv oluşturur ve
rem  requirements.txt içindeki kütüphaneleri kurar; sonra app.py'yi başlatır.
rem  Not: klasör adındaki parantezler "(2)" sorun çıkarmasın diye if (...) blokları
rem  yerine goto kullanılmıştır.
rem ---------------------------------------------------------------------------
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "VENV_PY=.venv\Scripts\python.exe"

if exist "%VENV_PY%" goto check_packages

echo [1/3] Sanal ortam (.venv) olusturuluyor...
python -m venv .venv
if exist "%VENV_PY%" goto check_packages
py -3 -m venv .venv
if exist "%VENV_PY%" goto check_packages
goto no_python

:check_packages
rem requirements.txt degismediyse kurulum atlanir (hizli acilis).
if not exist ".venv\requirements.kurulu" goto install
fc /b "requirements.txt" ".venv\requirements.kurulu" >nul 2>&1
if errorlevel 1 goto install
goto run

:install
echo [2/3] Kutuphaneler kuruluyor (ilk seferde birkac dakika surebilir)...
"%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto pip_error
copy /y "requirements.txt" ".venv\requirements.kurulu" >nul

:run
echo [3/3] Uygulama baslatiliyor: http://127.0.0.1:5000
echo       Kapatmak icin bu pencerede Ctrl+C'ye basin.
start "" cmd /c "timeout /t 6 /nobreak >nul & start http://127.0.0.1:5000"
"%VENV_PY%" app.py
echo.
echo Uygulama kapandi.
pause
exit /b 0

:no_python
echo.
echo HATA: Python bulunamadi. https://www.python.org adresinden Python 3.10 - 3.13 kurun
echo ve kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
pause
exit /b 1

:pip_error
echo.
echo HATA: Kutuphaneler kurulamadi. Internet baglantinizi kontrol edin.
echo Python surumunuz cok yeniyse (ornegin 3.14) torch kurulamayabilir; Python 3.12 kurup
echo bu klasordeki .venv klasorunu silin ve baslat.bat'i tekrar calistirin.
pause
exit /b 1
