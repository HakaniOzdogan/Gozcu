"""
Gözcü v1 eğitimi (yerel GPU).

- Eğitim bölümündeki füze görüntüleri KAT kez örneklenir (yalnızca train; val/test dokunulmaz).
- Renk tonu kaydırması çok düşük: koninin/hedefin rengi bilgi taşır.
- Kontrol noktaları her epoch kaydedilir; yarıda kalırsa: python egit_v1.py --devam
"""
import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
VERI = PROJE / "data" / "gozcu_v1"
CALISMA = PROJE / "runs"
FUZE = 3
KAT = 4


def fuze_ornekle():
    """train içindeki füze içeren görüntülerin KAT-1 kopyasını oluşturur (adları __kopyaN ile)."""
    img_d, lbl_d = VERI / "images" / "train", VERI / "labels" / "train"
    for eski in img_d.glob("*__kopya*"):
        eski.unlink()
    for eski in lbl_d.glob("*__kopya*"):
        eski.unlink()
    n = 0
    for lbl in list(lbl_d.glob("*.txt")):
        if any(l.split()[0] == str(FUZE) for l in lbl.read_text().splitlines() if l.strip()):
            for k in range(1, KAT):
                shutil.copy(img_d / f"{lbl.stem}.jpg", img_d / f"{lbl.stem}__kopya{k}.jpg")
                shutil.copy(lbl, lbl_d / f"{lbl.stem}__kopya{k}.txt")
            n += 1
    print(f"füze içeren train görüntüsü: {n} → {n * KAT} (x{KAT})", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--devam", action="store_true")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--batch", type=int, default=8)
    a = ap.parse_args()

    if a.devam:
        YOLO(CALISMA / "gozcu_v1_n640" / "weights" / "last.pt").train(resume=True)
        return

    fuze_ornekle()
    for cache in VERI.glob("labels/*.cache"):
        cache.unlink()
    model = YOLO("yolo11n.pt")
    model.train(
        data=str(VERI / "data.yaml"),
        imgsz=640,
        epochs=a.epochs,
        patience=25,
        batch=a.batch,
        workers=4,
        hsv_h=0.005,
        seed=42,
        project=str(CALISMA),
        name="gozcu_v1_n640",
        exist_ok=False,
        plots=True,
        verbose=False,
    )


if __name__ == "__main__":
    main()
