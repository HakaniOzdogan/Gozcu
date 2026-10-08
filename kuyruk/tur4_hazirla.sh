#!/bin/bash
# DVIDS 2. tur indirmesi bitince: (kuyruktaki hash_tur2 bitsin) → benzersiz → GDINO → tur-4 sayfaları. Claude'suz.
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8 HF_HUB_DISABLE_PROGRESS_BARS=1
P=.venv-veri/Scripts/python.exe
until grep -q "indirme bitti" $HOME/gozcu_indirme/dvids/tur2.log; do sleep 120; done
echo "$(date '+%m-%d %H:%M') DVIDS indirme bitti"
until $P tools/is_kuyrugu.py durum | grep -qE "^(bitti|hata) +hash_tur2"; do sleep 120; done
echo "$(date '+%m-%d %H:%M') hash_tur2 bitti"
$P -u tools/veri/benzersiz.py > data/havuz/benzersiz_tur4_oncesi.log 2>&1
echo "$(date '+%m-%d %H:%M') benzersiz bitti"; tail -7 data/havuz/benzersiz_tur4_oncesi.log
$P -u tools/veri/oneri_gdino.py > data/havuz/oneri8.log 2>&1
echo "$(date '+%m-%d %H:%M') GDINO: $(tail -1 data/havuz/oneri8.log)"
DENETIM_TUR=4 $P tools/veri/denetim_v2.py hepsini_ciz > /dev/null 2>&1
echo "$(date '+%m-%d %H:%M') tur-4 sayfaları: $(ls data/havuz/denetim/v2/ | grep -c '^sayfa_4_') sayfa, $(wc -l < data/havuz/denetim/v2/sayfa_listesi_4.txt) aday"
