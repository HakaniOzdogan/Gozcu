"""Havuzdan bir filtreye uyan rastgele görüntüleri kutularıyla tek sayfada gösterir.

    python havuz_ornek.py <kaynak> <not|*> <dosya_adı_içerir|*> <adet> <çıkış.jpg>
"""
import csv
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HAVUZ = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz")
RENK = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4"]
ISIM = ["savas", "heli", "iha", "fuze", "diger"]

kaynak, not_, icerir, adet, cikis = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
with open(HAVUZ / "kayit.csv", encoding="utf-8", newline="") as f:
    r = [x for x in csv.DictReader(f) if x["kaynak"] == kaynak
         and (not_ == "*" or x["not"] == not_) and (icerir == "*" or icerir in x["dosya"])]
secim = random.Random(3).sample(r, min(adet, len(r)))
W, H, KOL = 300, 225, 8
t = Image.new("RGB", (W * KOL, H * ((len(secim) + KOL - 1) // KOL)), "white")
for k, x in enumerate(secim):
    img = Image.open(HAVUZ / "images" / x["dosya"]).convert("RGB")
    iw, ih = img.size
    d = ImageDraw.Draw(img)
    lbl = HAVUZ / "labels" / (Path(x["dosya"]).stem + ".txt")
    if lbl.exists():
        for l in lbl.read_text().splitlines():
            c, cx, cy, w, h = l.split()
            cx, cy, w, h = float(cx) * iw, float(cy) * ih, float(w) * iw, float(h) * ih
            d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], outline=RENK[int(c)], width=max(3, iw // 150))
    img.thumbnail((W, H - 14))
    t.paste(img, ((k % KOL) * W, (k // KOL) * H + 14))
    ImageDraw.Draw(t).text(((k % KOL) * W + 3, (k // KOL) * H), f"{k} {x['siniflar']} {x['dosya'][:28]}", fill="black")
t.save(cikis, quality=85)
print(f"{len(r)} eşleşen, {len(secim)} gösterildi → {cikis}")
