set -e
apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0 > /dev/null 2>&1
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -1
pip install -q "ultralytics==8.4.172" litert-torch ai-edge-litert 2>&1 | tail -1
cd /m
python -c "
from ultralytics import YOLO
f = YOLO('yolo26s.pt').export(format='litert', imgsz=640)
print('SONUC', f)
from ai_edge_litert.interpreter import Interpreter
i = Interpreter(f); i.allocate_tensors()
print('GIRIS', i.get_input_details()[0]['shape'], 'CIKIS', [o['shape'] for o in i.get_output_details()])
import numpy as np
i.set_tensor(i.get_input_details()[0]['index'], np.random.rand(*i.get_input_details()[0]['shape']).astype('float32')); i.invoke()
o = i.get_tensor(i.get_output_details()[0]['index']); print('ORNEK', o[0,:3])
"
