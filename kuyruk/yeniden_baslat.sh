#!/bin/bash
# Bellek baskısı sonrası: GDINO bitince, boş RAM > 4 GB iken kuyruk yürütücüsü + DVIDS indir (tara bitince) başlar
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
P=.venv-veri/Scripts/python.exe
bos() { powershell -NoProfile -c "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB*10)"; }
tara_var() { powershell -NoProfile -c "@(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? { \$_.CommandLine -like '*dvids_fuze.py tara*' }).Count" | tr -d '\r'; }
# (kullanıcı 05/10: RAM serbest) GDINO beklenmiyor
echo "$(date +%H:%M) GDINO bitti (beklemeden geçildi)"
until [ "$(bos | tr -d '\r')" -gt 10 ]; do sleep 60; done
echo "$(date +%H:%M) boş RAM > 4 GB, kuyruk yürütücüsü başlıyor"
nohup $P -u tools/is_kuyrugu.py calistir >> kuyruk/yurutucu.log 2>&1 &
until [ "$(tara_var)" = "0" ]; do sleep 60; done
echo "$(date +%H:%M) DVIDS tara bitti, indir başlıyor"
$P -u tools/veri/dvids_fuze.py indir 2>&1 | sed -u -E 's/key-[0-9a-f]+/<gizli>/g' >> $HOME/gozcu_indirme/dvids/tur2.log
echo "$(date +%H:%M) DVIDS indir çıktı"
