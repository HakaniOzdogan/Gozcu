"""
Havuzdaki yakın kopyaları (aynı video kareleri, aynı fotoğrafın kopyaları) bulur.

    python yakin_kopya.py hash                  # parmak izlerini hesaplar → data/havuz/hash.npz
    python yakin_kopya.py ornek <alt> <ust>     # Hamming mesafesi [alt, ust] olan rastgele çiftlerden görsel örnek sayfası
    python yakin_kopya.py kumele <esik>         # esik ve altındaki çiftleri birleştirir → data/havuz/kumeler.csv

İki parmak izi birlikte kullanılır: pHash (frekans yapısı) ve dHash (parlaklık geçişleri).
Bir çift ancak İKİSİNDE de yakınsa kopya sayılır; bu, tek bir hash'in tesadüfi eşleşmelerini azaltır.
"""
import csv
import random
import sys
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image, ImageDraw

HAVUZ = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz")


VARYANT = (Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270,
           Image.Transpose.FLIP_LEFT_RIGHT)


def _iz(img):
    return int(str(imagehash.phash(img)), 16), int(str(imagehash.dhash(img)), 16)


def hash_hesapla():
    """Her görüntü için pHash/dHash + döndürülmüş/aynalanmış varyantların izleri (pv, dv: N x 4).
    Bazı hazır veri setleri aynı fotoğrafı 90° döndürülmüş kopyalarla şişiriyor; düz hash bunları yakalamaz.
    Önceki hash.npz'de varyantlı izi olan görüntüler yeniden hesaplanmaz."""
    dosyalar = sorted((HAVUZ / "images").glob("*.jpg"))
    eski = {}
    if (HAVUZ / "hash.npz").exists():
        z = np.load(HAVUZ / "hash.npz")
        if "pv" in z.files:
            eski = {a: k for k, a in enumerate(z["adlar"])}
    n = len(dosyalar)
    p, d = np.zeros(n, np.uint64), np.zeros(n, np.uint64)
    pv, dv = np.zeros((n, len(VARYANT)), np.uint64), np.zeros((n, len(VARYANT)), np.uint64)
    yeni = 0
    for i, f in enumerate(dosyalar):
        k = eski.get(f.name)
        if k is not None:
            p[i], d[i], pv[i], dv[i] = z["p"][k], z["d"][k], z["pv"][k], z["dv"][k]
            continue
        img = Image.open(f).convert("L")
        p[i], d[i] = _iz(img)
        for v, t in enumerate(VARYANT):
            pv[i, v], dv[i, v] = _iz(img.transpose(t))
        yeni += 1
        if yeni % 2000 == 0:
            print(f"  yeni {yeni} ({i + 1}/{n})", flush=True)
    np.savez(HAVUZ / "hash.npz", adlar=np.array([f.name for f in dosyalar]), p=p, d=d, pv=pv, dv=dv)
    print(f"hash hesaplandı: {n} görüntü ({yeni} yeni)")


def _yukle():
    z = np.load(HAVUZ / "hash.npz")
    return z["adlar"], z["p"], z["d"]


def _ciftler(ust: int):
    """Her iki hash'te de mesafesi <= ust olan bütün çiftler: (i, j, mesafe_p, mesafe_d)."""
    adlar, p, d = _yukle()
    sonuc = []
    for i in range(len(adlar) - 1):
        mp = np.bitwise_count(p[i] ^ p[i + 1:])
        md = np.bitwise_count(d[i] ^ d[i + 1:])
        js = np.nonzero((mp <= ust) & (md <= ust))[0]
        sonuc.extend((i, i + 1 + j, int(mp[j]), int(md[j])) for j in js)
    return adlar, sonuc


def ornek(alt: int, ust: int, adet: int = 12):
    adlar, ciftler = _ciftler(ust)
    ciftler = [c for c in ciftler if max(c[2], c[3]) >= alt]
    print(f"mesafe [{alt},{ust}] çift sayısı: {len(ciftler)}")
    secilen = random.Random(1).sample(ciftler, min(adet, len(ciftler)))
    H = 180
    satirlar = []
    for i, j, mp, md in secilen:
        a, b = (Image.open(HAVUZ / "images" / adlar[k]).convert("RGB") for k in (i, j))
        a, b = (x.resize((round(x.width * H / x.height), H)) for x in (a, b))
        s = Image.new("RGB", (a.width + b.width + 10, H + 16), "white")
        s.paste(a, (0, 16))
        s.paste(b, (a.width + 10, 16))
        ImageDraw.Draw(s).text((4, 2), f"p={mp} d={md}  {adlar[i][:40]} | {adlar[j][:40]}", fill="black")
        satirlar.append(s)
    if not satirlar:
        return
    t = Image.new("RGB", (max(s.width for s in satirlar), sum(s.height for s in satirlar)), "white")
    y = 0
    for s in satirlar:
        t.paste(s, (0, y))
        y += s.height
    cikis = HAVUZ / f"ornek_ciftler_{alt}_{ust}.jpg"
    t.save(cikis, quality=85)
    print(f"kaydedildi: {cikis}")


def kumele(esik: int):
    adlar, ciftler = _ciftler(esik)
    ebeveyn = list(range(len(adlar)))

    def bul(x):
        while ebeveyn[x] != x:
            ebeveyn[x] = ebeveyn[ebeveyn[x]]
            x = ebeveyn[x]
        return x

    for i, j, _, _ in ciftler:
        ebeveyn[bul(i)] = bul(j)
    with open(HAVUZ / "kumeler.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "kume"])
        w.writerows((adlar[i], bul(i)) for i in range(len(adlar)))
    kume_sayisi = len({bul(i) for i in range(len(adlar))})
    print(f"eşik {esik}: {len(ciftler)} yakın çift, {len(adlar)} görüntü → {kume_sayisi} benzersiz küme")


if __name__ == "__main__":
    komut = sys.argv[1]
    if komut == "hash":
        hash_hesapla()
    elif komut == "ornek":
        ornek(int(sys.argv[2]), int(sys.argv[3]))
    elif komut == "kumele":
        kumele(int(sys.argv[2]))
