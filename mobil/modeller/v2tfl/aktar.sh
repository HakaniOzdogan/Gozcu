set -e
apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0 > /dev/null 2>&1
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -1
pip install -q "ultralytics==8.4.172" litert-torch 2>&1 | tail -1
cd /m
for s in 640 960; do
python -c "
from ultralytics import YOLO
import shutil
f = YOLO('gozcu_v2_l960.pt').export(format='litert', imgsz=$s)
shutil.copy(f, 'gozcu_v2_$s.tflite'); print('SONUC', f)
"
done
ls -la /m/*.tflite
