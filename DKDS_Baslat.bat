@echo off
chcp 65001 >nul
rem DKDS demo panelini baslatir: cift tikla.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Kurulum yapılmamış. Önce DKDS_Kur.bat dosyasına çift tıklayın.
    pause
    exit /b 1
)
echo DKDS paneli açılıyor. Tarayıcı kendiliğinden açılmazsa http://localhost:8501 adresine gidin.
echo Kapatmak için bu pencereyi kapatın.
".venv\Scripts\python.exe" -m streamlit run app.py
pause
