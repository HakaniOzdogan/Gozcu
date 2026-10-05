"""Eğitim öncesi veri seti kontrolü: etiket geçerliliği, bölümler arası yakın kopya sızıntısı, eşleşmeyen dosyalar."""
import sys
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image

kok = Path(sys.argv[1])
esik = int(sys.argv[2]) if len(sys.argv) > 2 else 12
hatalar = []
hash_b = {}
adlar_b = {}
BOLUMLER = [b for b in ("train", "val", "test", "test_ek") if (kok / "images" / b).exists()]
for b in BOLUMLER:
    imgs = sorted((kok / "images" / b).glob("*.jpg"))
    lbls = {p.stem for p in (kok / "labels" / b).glob("*.txt")}
    eksik = [p.name for p in imgs if p.stem not in lbls]
    if eksik:
        hatalar.append(f"{b}: etiketsiz görüntü {len(eksik)}")
    for p in (kok / "labels" / b).glob("*.txt"):
        satirlar = [l for l in p.read_text().splitlines() if l.strip()]
        if not satirlar:
            hatalar.append(f"{b}/{p.name}: boş etiket")
        for l in satirlar:
            v = l.split()
            if len(v) != 5 or not v[0].isdigit() or not 0 <= int(v[0]) <= 4:
                hatalar.append(f"{b}/{p.name}: biçim hatası '{l}'")
                continue
            x, y, w, h = map(float, v[1:])
            if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                hatalar.append(f"{b}/{p.name}: koordinat aralık dışı '{l}'")
            elif w * h < 1e-5:
                hatalar.append(f"{b}/{p.name}: aşırı küçük kutu '{l}'")
    ph, dh = [], []
    for p in imgs:
        g = Image.open(p).convert("L")
        ph.append(int(str(imagehash.phash(g)), 16))
        dh.append(int(str(imagehash.dhash(g)), 16))
    hash_b[b] = (np.array(ph, np.uint64), np.array(dh, np.uint64))
    adlar_b[b] = [p.name for p in imgs]
    print(f"{b}: {len(imgs)} görüntü")

sizinti = 0
for a, c in [(x, y) for i, x in enumerate(BOLUMLER) for y in BOLUMLER[i + 1:]]:
    pa, da = hash_b[a]
    pc, dc = hash_b[c]
    for i in range(len(pa)):
        for j in np.nonzero((np.bitwise_count(pa[i] ^ pc) <= esik) & (np.bitwise_count(da[i] ^ dc) <= esik))[0]:
            sizinti += 1
            print(f"SIZINTI {a}/{adlar_b[a][i]} {c}/{adlar_b[c][j]}")
print(f"bölümler arası yakın kopya (eşik {esik}): {sizinti}")
print(f"etiket hatası: {len(hatalar)}")
for h in hatalar[:15]:
    print("  ", h)
