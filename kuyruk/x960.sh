#!/bin/bash
# 07/10: kullanıcı "bütçeyi düşünme, v2'yi zorla" → aynı v2 verisiyle YOLO11x 960, 150 ep, kosinüs (paralel oturum)
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
.venv-veri/Scripts/python.exe -u tools/egitim/colab_egit.py --ad gozcu_v2_x960 --veri data/gozcu_v2 \
  --model yolo11x.pt --imgsz 960 --epochs 150 --patience 1000 --kapanis 15 \
  --ek '{"cos_lr": true}' >> data/havuz/egitim_x.log 2>&1
