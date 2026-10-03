"""YOLO veri setinden sınıf başına rastgele örnekleri kutularıyla birlikte tek bir görüntüde toplar."""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

kok = Path(sys.argv[1])
cikis = Path(sys.argv[2])
ornek_sayisi = int(sys.argv[3]) if len(sys.argv) > 3 else 4
isimler = [s.split(":", 1)[1].strip() for s in (kok / "data.yaml").read_text(encoding="utf-8").splitlines()
           if s.startswith("  ") and ":" in s]
RENK = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4"]

sinif_dosyalari = {i: [] for i in range(len(isimler))}
for lbl in (kok / "labels" / "train").glob("*.txt"):
    for s in {int(l.split()[0]) for l in lbl.read_text().splitlines() if l.strip()}:
        sinif_dosyalari[s].append(lbl)

rng = random.Random(7)
H = 240
satirlar = []
for s, dosyalar in sinif_dosyalari.items():
    secilen = rng.sample(dosyalar, min(ornek_sayisi, len(dosyalar)))
    kareler = []
    for lbl in secilen:
        img = Image.open(kok / "images" / "train" / f"{lbl.stem}.jpg").convert("RGB")
        w, h = img.size
        d = ImageDraw.Draw(img)
        for l in lbl.read_text().splitlines():
            c, x, y, bw, bh = l.split()
            x, y, bw, bh = float(x) * w, float(y) * h, float(bw) * w, float(bh) * h
            d.rectangle([x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2], outline=RENK[int(c)], width=max(3, w // 200))
            d.text((x - bw / 2 + 4, y - bh / 2 + 2), isimler[int(c)], fill=RENK[int(c)])
        kareler.append(img.resize((round(w * H / h), H)))
    baslik = Image.new("RGB", (160, H), "white")
    ImageDraw.Draw(baslik).text((8, H // 2), isimler[s], fill="black")
    satir = Image.new("RGB", (160 + sum(k.width for k in kareler), H), "white")
    satir.paste(baslik, (0, 0))
    x = 160
    for k in kareler:
        satir.paste(k, (x, 0))
        x += k.width
    satirlar.append(satir)

tuval = Image.new("RGB", (max(r.width for r in satirlar), H * len(satirlar)), "white")
for i, r in enumerate(satirlar):
    tuval.paste(r, (0, i * H))
tuval.save(cikis, quality=88)
print(f"Kaydedildi: {cikis} | sınıf başına görüntü (train): "
      + ", ".join(f"{isimler[s]}={len(d)}" for s, d in sinif_dosyalari.items()))
