"""
Colab tarafında çalışır. İki görev:

    python colab_isci.py baslat <ad> <json_ayarlar>   # veriyi açar, eğitimi ARKA PLANDA başlatır, hemen döner
    python colab_isci.py durum <ad>                   # tek satır JSON durum basar

Sabit yollar kullanılır (kaldığı yerden devam için şart):
    /content/veri         veri seti (data.yaml içindeki path de bu)
    /content/runs/<ad>    eğitim çıktıları
    /content/devam.pt     (varsa) önceki oturumdan gelen kontrol noktası
"""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

VERI = Path("/content/veri")
RUNS = Path("/content/runs")
LOG = Path("/content/egitim.log")
PID = Path("/content/egitim.pid")
ULTRALYTICS = "ultralytics==8.4.172"

EGIT = r'''
import json, sys
from pathlib import Path
from ultralytics import YOLO
ad, ayar = sys.argv[1], json.loads(sys.argv[2])
# Erken durma + kapanış aşaması (kullanıcı kararı, v1 dersi): erken durma koşulu oluşunca eğitim DURMAZ;
# o noktanın üstüne KAPANIS epoch eklenir ve bu epoch'lar mozaik kapalı geçer (Ultralytics close_mosaic son
# N epoch'ta mozaiği kapatır; epochs'u "şimdi + KAPANIS" yapınca kapanış hemen başlar, lineer öğrenme hızı da
# hızla en düşük değerine iner). v1'de en iyi sonuç tam bu aşamada geldi (epoch 126).
SABIR = int(ayar.pop("sabir", 30))
KAPANIS = int(ayar.pop("kapanis", 10))
UST = int(ayar.get("epochs", 300))

def kapanis(tr):
    if tr.epochs < UST:                    # zaten kapanış aşamasında (devamda train_args.epochs da küçülmüş olur)
        return
    e = tr.epoch + 1                       # tamamlanan epoch (1 tabanlı, stopper.best_epoch ile aynı)
    # 07/10: elle kapanış: /content/KAPANIS_SIMDI = "<epoch sayısı> <mozaiksiz son epoch>" (ör. "25 15").
    # Minik iyileşmeler sabrı sürekli sıfırlarken öğrenme hızı yüksek kalıyordu; uzun ve yumuşak iniş daha iyi.
    bayrak = Path("/content/KAPANIS_SIMDI")
    if bayrak.exists():
        n, km = map(int, bayrak.read_text().split())
        bayrak.unlink()
        tr.epochs = tr.args.epochs = e + n
        tr.args.close_mosaic = km
        print(f"KAPANIS (elle): epoch {e}; {n} epoch kapanış, son {km} epoch mozaik kapalı, yeni bitiş {tr.epochs}",
              flush=True)
        return
    if e - tr.stopper.best_epoch >= SABIR and tr.epochs - e > KAPANIS:
        tr.epochs = tr.args.epochs = e + KAPANIS
        print(f"KAPANIS: erken durma noktası epoch {e} (en iyi epoch {tr.stopper.best_epoch}); "
              f"{KAPANIS} epoch mozaik kapalı kapanış eklendi, yeni bitiş {tr.epochs}", flush=True)

devam = Path("/content/devam.pt")
model = YOLO(str(devam)) if devam.exists() else YOLO(ayar.pop("model"))
model.add_callback("on_fit_epoch_end", kapanis)
if devam.exists():
    model.train(resume=True)
else:
    # yerleşik erken durma kapalı (çok büyük sabır): durma kararını kapanis() verir
    model.train(data="/content/veri/data.yaml", project="/content/runs", name=ad, exist_ok=True,
                patience=10**6, close_mosaic=KAPANIS, **ayar)
Path("/content/BITTI").write_text("ok")
'''


def hazirla_ve_egit(ad: str, ayar_json: str):
    """Arka planda: veriyi aç, paketi kur, eğitimi çalıştır. Bu sürecin PID'i 'çalışıyor' sayılır."""
    if not (VERI / "data.yaml").exists():
        with zipfile.ZipFile("/content/veri.zip") as z:
            z.extractall(VERI)
        os.remove("/content/veri.zip")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", ULTRALYTICS], check=True)
    subprocess.run([sys.executable, "-u", "/content/egit.py", ad, ayar_json])


def baslat(ad: str, ayar_json: str):
    # 08/10: veri açma + pip kurulumu exec zaman aşımını (900 sn) aşıyordu → izleme oturumu kapatıyordu.
    # Artık her şey ayrık bir süreçte; bu komut hemen döner.
    Path("/content/egit.py").write_text(EGIT)
    Path("/content/BITTI").unlink(missing_ok=True)
    with open(LOG, "a") as log:
        p = subprocess.Popen([sys.executable, "-u", "/content/colab_isci.py", "hazirla_ve_egit", ad, ayar_json],
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    PID.write_text(str(p.pid))
    print(json.dumps({"basladi": True, "pid": p.pid}))


def durum(ad: str):
    pid = int(PID.read_text()) if PID.exists() else None
    calisiyor = bool(pid) and Path(f"/proc/{pid}").exists() and \
        "zombie" not in Path(f"/proc/{pid}/status").read_text().lower()
    rc = RUNS / ad / "results.csv"
    # Satır saymak yanlış olur: devam eden oturumda dosya yalnızca bu oturumun epoch'larını içerir.
    # Son satırın ilk sütunu gerçek epoch numarasıdır.
    satirlar = rc.read_text().strip().splitlines() if rc.exists() else []
    epoch = int(float(satirlar[-1].split(",")[0])) if len(satirlar) > 1 else 0
    son = LOG.read_text(errors="ignore").strip().splitlines()[-3:] if LOG.exists() else []
    print(json.dumps({"calisiyor": calisiyor, "epoch": epoch, "bitti": Path("/content/BITTI").exists(),
                      "hata": any("Traceback" in s or "Error" in s for s in son),
                      "son": [s[-160:] for s in son]}, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1] == "baslat":
        baslat(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "hazirla_ve_egit":
        hazirla_ve_egit(sys.argv[2], sys.argv[3])
    else:
        durum(sys.argv[2])
