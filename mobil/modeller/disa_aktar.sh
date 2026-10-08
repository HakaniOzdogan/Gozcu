set -e
apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0 > /dev/null
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -1
pip install -q "ultralytics==8.4.172" litert-torch 2>&1 | tail -1
cd /m && python -c "
from ultralytics import YOLO
m = YOLO('gozcu_v1_n640.pt')
print('SONUC', m.export(format='litert', imgsz=640))
"
ls -la /m
