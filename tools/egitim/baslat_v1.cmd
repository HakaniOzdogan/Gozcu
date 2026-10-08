@echo off
rem Gözcü v1 eğitimini terminalden bağımsız başlatır; çıktı runs_egitim_v1.log dosyasına gider.
rem Yarıda kalırsa kaldığı yerden devam:  baslat_v1.cmd --devam
set PYTHONIOENCODING=utf-8
cd /d "%~dp0..\.."
if "%~1"=="--devam" (
  ".venv-veri\Scripts\python.exe" -u tools\egitim\egit_v1.py --devam >> runs_egitim_v1.log 2>&1
) else (
  ".venv-veri\Scripts\python.exe" -u tools\egitim\egit_v1.py --epochs 200 > runs_egitim_v1.log 2>&1
)
echo CIKIS=%ERRORLEVEL%>> runs_egitim_v1.log
