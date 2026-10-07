#!/bin/bash
# 07/10: oturum 11 → 13 geçişi, sonra yerel izlemeyi yeniden başlat
cd /d/Users/Hakan/Desktop/Proje/Gozcu
export PYTHONIOENCODING=utf-8
cd tools/egitim && ../../.venv-veri/Scripts/python.exe -u oturum_gecis.py --eski 11 --yeni 13 >> ../../data/havuz/egitim_v2.log 2>&1
cd ../..
.venv-veri/Scripts/python.exe -u tools/egitim/colab_egit.py --ad gozcu_v2_l960 --veri data/gozcu_v2 --model yolo11l.pt --imgsz 960 >> data/havuz/egitim_v2.log 2>&1
