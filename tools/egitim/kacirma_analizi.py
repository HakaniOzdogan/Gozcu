"""
Kaçırılan hedeflerin ne kadar "yakın" kaçtığını ölçer (07/10). Doğrulama setinde her etiket kutusu için:
  yakalandi     : aynı sınıf, IoU>=0.5, güven>=ESIK
  dusuk_guven   : aynı sınıf, IoU>=0.5 ama güven ESIK altında (model gördü, emin olamadı)
  yanlis_sinif  : başka sınıf, IoU>=0.5, güven>=0.1 (yeri doğru, türü yanlış)
  kotu_kutu     : aynı sınıf, 0.1<=IoU<0.5, güven>=0.1 (yeri yakın, kutu kaymış)
  hic_gormedi   : hiçbiri
Boyut: küçük (<%1 alan), orta (<%10), büyük.

    python kacirma_analizi.py [--esik 0.25]
"""
import argparse
import csv
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from ultralytics import YOLO

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
VERI = PROJE / "data" / "gozcu_v2"
SINIFLAR = ["ucak", "helikopter", "iha", "fuze"]


def iou(a, b):
    x1, y1 = np.maximum(a[0], b[:, 0]), np.maximum(a[1], b[:, 1])
    x2, y2 = np.minimum(a[2], b[:, 2]), np.minimum(a[3], b[:, 3])
    kes = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return kes / ((a[2] - a[0]) * (a[3] - a[1]) + (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) - kes + 1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esik", type=float, default=0.25)
    ap.add_argument("--bolum", default="val")
    a = ap.parse_args()
    kopya = PROJE / "runs" / "gozcu_v2_l960" / "olcum_agirlik.pt"
    shutil.copy(PROJE / "runs" / "gozcu_v2_l960" / "last.pt", kopya)
    model = YOLO(str(kopya))
    sonuc_say = defaultdict(Counter)          # (sinif, boyut) -> durum sayısı
    ornekler = []
    for s in model.predict(str(VERI / "images" / a.bolum), imgsz=960, conf=0.01, half=True, stream=True,
                           verbose=False, batch=2):
        p = Path(s.path)
        h, w = s.orig_shape
        tx, tc, tg = s.boxes.xyxy.cpu().numpy(), s.boxes.cls.cpu().numpy().astype(int), s.boxes.conf.cpu().numpy()
        for l in (VERI / "labels" / a.bolum / f"{p.stem}.txt").read_text().splitlines():
            if not l.strip():
                continue
            c, x, y, bw, bh = l.split()
            c, x, y, bw, bh = int(c), float(x), float(y), float(bw), float(bh)
            g = np.array([(x - bw / 2) * w, (y - bh / 2) * h, (x + bw / 2) * w, (y + bh / 2) * h])
            alan = bw * bh
            boyut = "kucuk" if alan < 0.01 else "orta" if alan < 0.1 else "buyuk"
            ious = iou(g, tx) if len(tx) else np.zeros(0)
            ayni = tc == c
            if len(ious) and ((ious >= 0.5) & ayni & (tg >= a.esik)).any():
                durum = "yakalandi"
            elif len(ious) and ((ious >= 0.5) & ayni).any():
                durum = "dusuk_guven"
            elif len(ious) and ((ious >= 0.5) & ~ayni & (tg >= 0.1)).any():
                durum = "yanlis_sinif"
            elif len(ious) and ((ious >= 0.1) & (ious < 0.5) & ayni & (tg >= 0.1)).any():
                durum = "kotu_kutu"
            else:
                durum = "hic_gormedi"
            sonuc_say[(SINIFLAR[c], boyut)][durum] += 1
            if durum != "yakalandi":
                en = float(ious.max()) if len(ious) else 0.0
                ornekler.append({"dosya": p.name, "sinif": SINIFLAR[c], "boyut": boyut, "durum": durum,
                                 "en_iyi_iou": round(en, 3)})
    durumlar = ["yakalandi", "dusuk_guven", "yanlis_sinif", "kotu_kutu", "hic_gormedi"]
    toplam = Counter()
    print(f"eşik {a.esik} | sınıf/boyut | " + " | ".join(durumlar))
    for (s, b), c in sorted(sonuc_say.items()):
        n = sum(c.values())
        toplam.update(c)
        print(f"{s:10s} {b:6s} n={n:5d} | " + " | ".join(f"{c[d] / n * 100:5.1f}%" for d in durumlar))
    n = sum(toplam.values())
    print("TOPLAM n=%d | " % n + " | ".join(f"{d} {toplam[d] / n * 100:.1f}%" for d in durumlar))
    with open(PROJE / "runs" / "gozcu_v2_l960" / "kacirma_ornekleri.csv", "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=ornekler[0].keys())
        wr.writeheader()
        wr.writerows(ornekler)
    print("BİTTİ")


if __name__ == "__main__":
    main()
