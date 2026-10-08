#!/bin/bash
# secim bitince: veri_kontrol → temizse Colab L4 YOLO11l 960 eğitimi (ayrık zincir, 05/10)
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
until grep -q "^5)" data/havuz/secim_v2.log; do sleep 20; done
.venv-veri/Scripts/python.exe -u tools/veri/veri_kontrol.py data/gozcu_v2 > data/havuz/veri_kontrol_v2.log 2>&1
if grep -q "yakın kopya (eşik 12): 0$" data/havuz/veri_kontrol_v2.log && grep -q "etiket hatası: 0$" data/havuz/veri_kontrol_v2.log; then
  echo "$(date +%H:%M) kontrol temiz, eğitim başlıyor" >> data/havuz/egitim_zinciri.log
  .venv-veri/Scripts/python.exe -u tools/egitim/colab_egit.py --ad gozcu_v2_l960 --veri data/gozcu_v2 --model yolo11l.pt --imgsz 960 >> data/havuz/egitim_v2.log 2>&1
else
  echo "$(date +%H:%M) KONTROL TEMİZ DEĞİL, eğitim başlatılmadı (veri_kontrol_v2.log)" >> data/havuz/egitim_zinciri.log
fi
