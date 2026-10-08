set -e
apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0 > /dev/null
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -1
pip install -q "ultralytics==8.4.172" litert-torch 2>&1 | tail -1
cd /m
for b in s m; do
python -c "
from ultralytics import YOLO
m = YOLO('yolo11$b.pt')
try:
    print('SONUC', m.export(format='litert', imgsz=640, half=True))
except Exception as e:
    print('half olmadi', e); print('SONUC', m.export(format='litert', imgsz=640))
"
done
ls -laR /m | grep -i tflite
