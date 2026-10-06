"""
Etiket kutusu tutarlılığı: eğitim sırasındaki v2 kontrol noktasını eğitim setinde çalıştırır ve her etiket kutusunu
aynı sınıftaki en iyi model kutusuyla karşılaştırır (IoU). Kaynak ve sınıf bazında özet verir; modelin emin olup
etiketle orta düzeyde örtüştüğü kutuları (muhtemel gevşek/kaymış etiket) denetim için listeler.

    python kutu_tutarlilik.py [--agirlik runs/gozcu_v2_l960/last.pt] [--bolum train]

Çıktı: runs/gozcu_v2_l960/kutu_tutarlilik_ozet.csv, kutu_tutarlilik_supheli.csv
"""
import argparse
import csv
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np
from ultralytics import YOLO

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
VERI = PROJE / "data" / "gozcu_v2"
SINIFLAR = ["ucak", "helikopter", "iha", "fuze"]


def xywhn_xyxy(b, w, h):
    x, y, bw, bh = b
    return np.array([(x - bw / 2) * w, (y - bh / 2) * h, (x + bw / 2) * w, (y + bh / 2) * h])


def iou(a, b):
    x1, y1 = np.maximum(a[0], b[:, 0]), np.maximum(a[1], b[:, 1])
    x2, y2 = np.minimum(a[2], b[:, 2]), np.minimum(a[3], b[:, 3])
    kes = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return kes / ((a[2] - a[0]) * (a[3] - a[1]) + (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) - kes + 1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agirlik", default="runs/gozcu_v2_l960/last.pt")
    ap.add_argument("--bolum", default="train")
    a = ap.parse_args()
    kopya = PROJE / "runs" / "gozcu_v2_l960" / "olcum_agirlik.pt"     # eğitim last.pt'yi değiştirirken okumayalım
    shutil.copy(PROJE / a.agirlik, kopya)
    model = YOLO(str(kopya))
    kaynak = {r["dosya"]: r["kaynak"] for r in csv.DictReader(open(VERI / "manifest.csv", encoding="utf-8"))}
    goruntuler = sorted((VERI / "images" / a.bolum).glob("*.jpg"))
    ozet = defaultdict(list)                  # (kaynak, sınıf) -> [en iyi IoU]
    supheli = []
    # klasör kaynak: liste verilirse Ultralytics bütün görüntüleri aynı anda açmaya çalışıyor (Errno 22)
    for i, sonuc in enumerate(model.predict(str(VERI / "images" / a.bolum), imgsz=960, conf=0.25, half=True,
                                            stream=True, verbose=False, batch=4)):
        p = Path(sonuc.path)
        h, w = sonuc.orig_shape
        tah = sonuc.boxes
        t_xyxy, t_cls, t_conf = tah.xyxy.cpu().numpy(), tah.cls.cpu().numpy().astype(int), tah.conf.cpu().numpy()
        for l in (VERI / "labels" / a.bolum / f"{p.stem}.txt").read_text().splitlines():
            if not l.strip():
                continue
            c, *b = l.split()
            c = int(c)
            g = xywhn_xyxy(list(map(float, b)), w, h)
            m = t_cls == c
            if m.any():
                ious = iou(g, t_xyxy[m])
                j = int(ious.argmax())
                en, guven = float(ious[j]), float(t_conf[m][j])
            else:
                en, guven = 0.0, 0.0
            ozet[(kaynak.get(p.name, "?"), SINIFLAR[c])].append(en)
            if guven >= 0.6 and 0.5 <= en < 0.8:
                supheli.append({"dosya": p.name, "kaynak": kaynak.get(p.name, "?"), "sinif": SINIFLAR[c],
                                "iou": round(en, 3), "guven": round(guven, 3)})
        if i % 1000 == 0:
            print(f"{i}/{len(goruntuler)}", flush=True)
    satirlar = []
    for (k, s), v in sorted(ozet.items()):
        v = np.array(v)
        satirlar.append({"kaynak": k, "sinif": s, "kutu": len(v), "ort_iou": round(float(v[v >= 0.5].mean()) if (v >= 0.5).any() else 0, 3),
                         "gevsek_0.5-0.8_%": round(float(((v >= 0.5) & (v < 0.8)).mean() * 100), 1),
                         "kacan_<0.5_%": round(float((v < 0.5).mean() * 100), 1)})
    cikis = PROJE / "runs" / "gozcu_v2_l960"
    for ad, veri in (("kutu_tutarlilik_ozet.csv", satirlar), ("kutu_tutarlilik_supheli.csv", supheli)):
        if veri:
            with open(cikis / ad, "w", encoding="utf-8", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=veri[0].keys())
                wr.writeheader()
                wr.writerows(veri)
    print("BİTTİ")
    for s in sorted(satirlar, key=lambda r: -r["kutu"]):
        print(s)
    print("şüpheli kutu:", len(supheli))


if __name__ == "__main__":
    main()
