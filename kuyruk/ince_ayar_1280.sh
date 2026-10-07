#!/bin/bash
# 07/10: v2 (960) bitince best.pt'den 1280 px ince ayar (kullanıcı: CU önemsiz, en kaliteli model)
cd /d/Users/Hakan/Desktop/Proje/Gozcu
export PYTHONIOENCODING=utf-8
until grep -q "EĞİTİM BİTTİ" data/havuz/egitim_v2.log && [ -f runs/gozcu_v2_l960/best.pt ]; do sleep 60; done
sleep 120
echo "$(date +%H:%M:%S) v2 bitti → 1280 ince ayar başlıyor" >> data/havuz/egitim_zinciri.log
.venv-veri/Scripts/python.exe -u tools/egitim/colab_egit.py --ad gozcu_v2_l1280_ft --veri data/gozcu_v2 \
  --baslangic runs/gozcu_v2_l960/best.pt --imgsz 1280 --epochs 30 --patience 1000 --kapanis 30 \
  --ek '{"optimizer": "SGD", "lr0": 0.003, "lrf": 0.1, "cos_lr": true, "warmup_epochs": 1, "mosaic": 0.0}' \
  >> data/havuz/egitim_ft.log 2>&1
