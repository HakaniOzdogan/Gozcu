#!/bin/bash
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8 HF_HUB_DISABLE_PROGRESS_BARS=1
P=.venv-veri/Scripts/python.exe
$P -u tools/veri/benzersiz.py > data/havuz/benzersiz_tur5_oncesi.log 2>&1
echo "$(date '+%H:%M') benzersiz bitti"; tail -7 data/havuz/benzersiz_tur5_oncesi.log
DENETIM_TUR=5 $P tools/veri/denetim_v2.py hepsini_ciz > /dev/null 2>&1
echo "$(date '+%H:%M') tur-5 sayfaları: $(ls data/havuz/denetim/v2/ | grep -c '^sayfa_5_') sayfa, $(wc -l < data/havuz/denetim/v2/sayfa_listesi_5.txt) aday"
$P -u tools/veri/oneri_gdino.py > data/havuz/oneri10.log 2>&1
echo "$(date '+%H:%M') GDINO (Commons/Kaggle): $(tail -1 data/havuz/oneri10.log)"
$P -u tools/veri/benzersiz.py > data/havuz/benzersiz_tur6_oncesi.log 2>&1
echo "$(date '+%H:%M') benzersiz (tur6 öncesi) bitti"
