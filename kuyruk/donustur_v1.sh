#!/bin/bash
# 07/10: v1 (YOLO11n 640) → TFLite (FP16 + INT8) telefon uygulaması testi için; ayrı venv (veri hattını bozmasın)
cd "$(dirname "$0")/.."
PY=$HOME/AppData/Local/Programs/Python/Python311/python.exe
[ -d .venv-donustur ] || $PY -m venv .venv-donustur
.venv-donustur/Scripts/python.exe -m pip install -q --upgrade pip
.venv-donustur/Scripts/python.exe -m pip install -q "ultralytics==8.4.172" "tensorflow-cpu>=2.16,<2.20" onnx onnxslim onnx2tf sng4onnx onnx_graphsurgeon tf_keras
mkdir -p mobil/modeller
cp runs/gozcu_v1_n640/weights/best.pt mobil/modeller/gozcu_v1_n640.pt
cd mobil/modeller
PYTHONIOENCODING=utf-8 ../../.venv-donustur/Scripts/python.exe -c "
from ultralytics import YOLO
m=YOLO('gozcu_v1_n640.pt'); print(m.names)
print(m.export(format='tflite', imgsz=640, half=True))
"
ls -la
