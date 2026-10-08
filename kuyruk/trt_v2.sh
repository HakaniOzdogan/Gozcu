#!/bin/bash
# 07/10: v2 best.pt → TensorRT FP16 engine (RTX 3050 Ti) bilgisayar demosu için
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
mkdir -p mobil/modeller
cp runs/gozcu_v2_l960/best.pt mobil/modeller/gozcu_v2_l960.pt
cd mobil/modeller
../../.venv-veri/Scripts/python.exe -c "
from ultralytics import YOLO
print('SONUC', YOLO('gozcu_v2_l960.pt').export(format='engine', imgsz=960, half=True, device=0, workspace=2))
"
