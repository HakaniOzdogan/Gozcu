# Telefon modeli: YOLO26s 640 (NMS'siz, DFL'siz; uç cihaz için). 08/10 kullanıcı isteği.
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
.venv-veri/Scripts/python.exe -u tools/egitim/colab_egit.py --ad gozcu_tel_26s640 --veri data/gozcu_v2_640 \
  --model yolo26s.pt --imgsz 640 --epochs 200 --patience 40 --kapanis 20 \
  --ek '{"cos_lr": true}' >> data/havuz/egitim_tel.log 2>&1
