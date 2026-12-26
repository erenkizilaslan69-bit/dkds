@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ============================================================
echo  DKDS - Ders Kitabı Denetim Sistemi: KURULUM
echo ============================================================
echo.

rem --- 1. Python'u bul (once "py" baslatici, sonra "python"; Microsoft Store kisayolu gercek Python degildir)
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY (
    python --version >nul 2>&1 && set "PY=python"
)
if not defined PY goto python_yok

rem --- 2. Surum kontrolu (3.10 ya da ustu gerekir)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto python_eski
for /f "delims=" %%v in ('%PY% --version') do echo Python bulundu: %%v
echo.

rem --- 3. Sanal ortam
if exist ".venv\Scripts\python.exe" (
    echo Sanal ortam zaten var, yeniden kullaniliyor.
) else (
    echo Sanal ortam olusturuluyor...
    %PY% -m venv .venv
    if errorlevel 1 goto hata
)

rem --- 4. Gereksinimler
echo.
echo Gereksinimler yukleniyor. Bu adim internet baglantisi ister ve birkac dakika surebilir...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto pip_hata

rem --- 5. Kurulum denemesi
echo.
echo Kurulum denetleniyor...
".venv\Scripts\python.exe" -W ignore -c "import fitz, streamlit, openpyxl; from dkds.analiz.morfoloji import Morfoloji; assert Morfoloji().gecerli_mi('kitap')"
if errorlevel 1 goto hata

if not exist "veri" mkdir veri
if not exist "cikti" mkdir cikti

echo.
echo ============================================================
echo  Kurulum tamamlandı.
echo  Paneli açmak için DKDS_Baslat.bat dosyasına çift tıklayın.
echo ============================================================
echo.
choice /c EH /n /m "Panel şimdi açılsın mı? (E/H): "
if errorlevel 2 goto bitis
call DKDS_Baslat.bat
goto bitis

:python_yok
echo HATA: Bilgisayarda Python bulunamadı.
echo.
echo Ne yapmalısınız:
echo   1. https://www.python.org/downloads/ adresinden Python 3.11 ya da daha yenisini indirin.
echo   2. Kurulum penceresinde en altaki "Add python.exe to PATH" kutusunu İŞARETLEYİN.
echo   3. Kurulum bitince bu pencereyi kapatıp DKDS_Kur.bat dosyasını yeniden çalıştırın.
echo.
echo Not: Windows'un "Microsoft Store" kısayolu gerçek Python değildir; yukarıdaki adresten kurun.
goto bitis

:python_eski
echo HATA: Python bulundu ama sürümü eski. DKDS için Python 3.10 ya da daha yenisi gerekir.
echo https://www.python.org/downloads/ adresinden güncel sürümü kurup DKDS_Kur.bat dosyasını yeniden çalıştırın.
goto bitis

:pip_hata
echo.
echo HATA: Gereksinimler yüklenemedi. Olası nedenler:
echo   - İnternet bağlantısı yok ya da kurum ağı pip sunucusuna (pypi.org) izin vermiyor.
echo   - Güvenlik duvarı/vekil sunucu (proxy) engelliyor: BT birimine "pypi.org ve files.pythonhosted.org erişimi" gerektiğini söyleyin.
echo Bağlantıyı düzelttikten sonra DKDS_Kur.bat dosyasını yeniden çalıştırın; kaldığı yerden devam eder.
goto bitis

:hata
echo.
echo HATA: Kurulum tamamlanamadı. Yukarıdaki mesajları kaydedip geliştiriciye iletin.

:bitis
echo.
pause
endlocal
