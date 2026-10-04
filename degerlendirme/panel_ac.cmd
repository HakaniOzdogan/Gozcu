@echo off
rem Gözcü değerlendirme panelini açar: http://127.0.0.1:8765
cd /d "%~dp0.."
".venv-veri\Scripts\python.exe" degerlendirme\panel.py %*
