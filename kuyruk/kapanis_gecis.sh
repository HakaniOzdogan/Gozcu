#!/bin/bash
# 07/10: Colab oturum 11'de eğitimi durdur → last.pt'den devam + elle kapanış (25 epoch, son 15 mozaiksiz)
cd /d/Users/Hakan/Desktop/Proje/Gozcu
export MSYS_NO_PATHCONV=1
OT=gozcu-v2-l960-11
R="docker run --rm -i -v colab_giris_pro:/root/.config/colab-cli gozcu-colab exec -s $OT --timeout 120"
echo "import os,signal,shutil,time
from pathlib import Path
pid=int(Path('/content/egitim.pid').read_text())
try:
    os.killpg(os.getpgid(pid), signal.SIGTERM)
except Exception as e:
    print('kill', e)
for _ in range(30):
    if not Path(f'/proc/{pid}').exists(): break
    time.sleep(1)
shutil.copy('/content/runs/gozcu_v2_l960/weights/last.pt','/content/devam.pt')
Path('/content/KAPANIS_SIMDI').write_text('25 15')
print('DURDURULDU', os.path.getsize('/content/devam.pt'))" | timeout 200 $R 2>&1 | tail -2
docker run --rm -v colab_giris_pro:/root/.config/colab-cli -v "$(pwd -W)/tools/egitim:/kod" gozcu-colab \
  upload -s $OT /kod/colab_isci.py /content/colab_isci.py 2>&1 | tail -1
echo "import subprocess,sys
r=subprocess.run([sys.executable,'/content/colab_isci.py','baslat','gozcu_v2_l960','{\"sabir\": 30, \"kapanis\": 10, \"epochs\": 300}'],capture_output=True,text=True)
print(r.stdout[-300:], r.stderr[-500:])" | timeout 600 $R 2>&1 | tail -2
