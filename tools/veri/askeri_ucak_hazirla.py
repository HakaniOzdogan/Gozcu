"""
Kaggle "Military Aircraft Detection Dataset" zip'inden Gözcü sınıflarını seçip YOLO formatına çevirir.

Zip açılmaz; görüntüler zip içinden tek tek okunur, uzun kenarı en fazla 1280 px'e küçültülür.
Kullanım:
    python askeri_ucak_hazirla.py --zip C:/Users/Hakan/gozcu_indirme/militaryaircraftdetectiondataset.zip \
        --cikis D:/Users/Hakan/Desktop/Proje/Gozcu/data/askeri_ucak --sinif-basi 2500
Önce yalnızca sınıf sayımı için:  --sadece-say
"""
import argparse
import csv
import hashlib
import io
import json
import random
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

SINIFLAR = ["savas_ucagi", "helikopter", "iha", "fuze", "diger_ucak"]

# Kaggle tipi -> Gözcü sınıfı. Listede olmayan tip "diger_ucak" sayılır (bombardıman, nakliye, yolcu...).
ESLESTIRME = {
    **{t: "savas_ucagi" for t in [
        "A10", "AV8B", "EF2000", "F117", "F14", "F15", "F16", "F18", "F2", "F22", "F35", "F4", "FCK1",
        "J10", "J20", "J35", "J36", "J50", "JAS39", "JF17", "JH7", "KAAN", "KF21", "Mig29", "Mig31",
        "Mirage2000", "Rafale", "Su24", "Su25", "Su34", "Su47", "Su57", "Tejas", "Tornado", "X29",
        "X32", "YF23", "Su27", "Su30", "Su35"]},
    **{t: "helikopter" for t in [
        "AH64", "CH47", "CH53", "Ka27", "Ka52", "Mi24", "Mi26", "Mi28", "Mi8", "NH90", "UH60",
        "Z10", "Z19", "Z21"]},
    # WZ9 (Divine Eagle) ve WZ10 adları helikopteri çağrıştırsa da İHA'dır; görüntülerle doğrulandı.
    **{t: "iha" for t in [
        "AKINCI", "KIZILELMA", "MQ20", "MQ25", "MQ28", "MQ35", "MQ9", "RQ4", "TB001", "TB2", "WZ7",
        "WZ9", "WZ10", "XQ58"]},
}
# Tiltrotorlar (V22, V280) ne helikopter ne uçak; kutuları "diger_ucak" olur.

UZUN_KENAR = 1280


def sinif_bul(tip: str) -> str:
    return ESLESTIRME.get(tip, "diger_ucak")


def etiketleri_oku(zf: zipfile.ZipFile) -> dict[str, list[dict]]:
    """dataset/*.csv dosyalarından görüntü başına kutu listesi."""
    etiketler = defaultdict(list)
    for ad in zf.namelist():
        if ad.startswith("dataset/") and ad.endswith(".csv"):
            metin = zf.read(ad).decode("utf-8")
            for satir in csv.DictReader(io.StringIO(metin)):
                etiketler[satir["filename"]].append(satir)
    return etiketler


def _iou(a, b):
    ax1, ay1, ax2, ay2 = (float(a[c]) for c in ("xmin", "ymin", "xmax", "ymax"))
    bx1, by1, bx2, by2 = (float(b[c]) for c in ("xmin", "ymin", "xmax", "ymax"))
    i = max(0, min(ax2, bx2) - max(ax1, bx1)) * max(0, min(ay2, by2) - max(ay1, by1))
    return i / ((ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - i)


def celiskili_mi(kutular) -> bool:
    """Aynı nesne farklı Gözcü sınıflarıyla iki kez etiketlenmişse görüntü güvenilmez."""
    return any(sinif_bul(a["class"]) != sinif_bul(b["class"]) and _iou(a, b) > 0.7
               for i, a in enumerate(kutular) for b in kutular[i + 1:])


def ornekle(etiketler, sinif_basi: int, tohum: int) -> list[str]:
    """Her hedef sınıfı için en fazla sinif_basi görüntü seç (diger_ucak hedef değil, eşlik eder)."""
    rng = random.Random(tohum)
    sinif_gorselleri = defaultdict(list)
    for gorsel, kutular in etiketler.items():
        if celiskili_mi(kutular):
            continue
        for s in {sinif_bul(k["class"]) for k in kutular}:
            sinif_gorselleri[s].append(gorsel)
    secilen = set()
    for s in ["iha", "helikopter", "savas_ucagi"]:          # az olan önce: çakışmalar onların lehine
        aday = [g for g in sinif_gorselleri[s] if g not in secilen]
        rng.shuffle(aday)
        mevcut = sum(1 for g in secilen if s in {sinif_bul(k["class"]) for k in etiketler[g]})
        secilen.update(aday[:max(0, sinif_basi - mevcut)])
    # Yalnızca "diger_ucak" içeren görüntülerden negatif benzeri örnek (karıştırılabilir uçaklar)
    diger = [g for g in sinif_gorselleri["diger_ucak"]
             if {sinif_bul(k["class"]) for k in etiketler[g]} == {"diger_ucak"}]
    rng.shuffle(diger)
    secilen.update(diger[:sinif_basi])        # dengeli veri: diger_ucak da diğer sınıflar kadar
    return sorted(secilen)


def bolme(gorsel: str) -> str:
    h = int(hashlib.md5(gorsel.encode()).hexdigest(), 16) % 100
    return "train" if h < 80 else "val" if h < 90 else "test"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--cikis")
    ap.add_argument("--sinif-basi", type=int, default=2500)
    ap.add_argument("--tohum", type=int, default=42)
    ap.add_argument("--sadece-say", action="store_true")
    a = ap.parse_args()

    zf = zipfile.ZipFile(a.zip)
    etiketler = etiketleri_oku(zf)
    tip_sayim = Counter(k["class"] for ks in etiketler.values() for k in ks)
    print(f"Toplam görüntü: {len(etiketler)} | toplam kutu: {sum(tip_sayim.values())}")
    print("Sınıf eşleşmesi (kutu sayısı):", json.dumps(
        Counter({s: sum(n for t, n in tip_sayim.items() if sinif_bul(t) == s) for s in SINIFLAR})))
    print("diger_ucak'a düşen tipler:", sorted(t for t in tip_sayim if t not in ESLESTIRME))
    if a.sadece_say:
        return

    cikis = Path(a.cikis)
    for b in ("train", "val", "test"):
        (cikis / "images" / b).mkdir(parents=True, exist_ok=True)
        (cikis / "labels" / b).mkdir(parents=True, exist_ok=True)

    secilen = ornekle(etiketler, a.sinif_basi, a.tohum)
    zip_adlari = {Path(n).stem: n for n in zf.namelist() if n.startswith("dataset/") and n.endswith(".jpg")}
    sayim, bolum_sayim, kaynak = Counter(), Counter(), []
    for i, g in enumerate(secilen, 1):
        if g not in zip_adlari:
            continue
        img = Image.open(io.BytesIO(zf.read(zip_adlari[g]))).convert("RGB")
        w, h = img.size
        olcek = min(1.0, UZUN_KENAR / max(w, h))
        if olcek < 1:
            img = img.resize((round(w * olcek), round(h * olcek)), Image.LANCZOS)
        satirlar = []
        for k in etiketler[g]:
            x1, y1, x2, y2 = (float(k[c]) for c in ("xmin", "ymin", "xmax", "ymax"))
            x1, x2 = max(0, x1), min(w, x2)
            y1, y2 = max(0, y1), min(h, y2)
            if x2 - x1 < 2 or y2 - y1 < 2:
                continue
            s = sinif_bul(k["class"])
            sayim[s] += 1
            satirlar.append(f"{SINIFLAR.index(s)} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} "
                            f"{(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}")
        b = bolme(g)
        bolum_sayim[b] += 1
        img.save(cikis / "images" / b / f"mad_{g}.jpg", quality=90)
        (cikis / "labels" / b / f"mad_{g}.txt").write_text("\n".join(satirlar))
        kaynak.append({"dosya": f"mad_{g}.jpg", "bolum": b,
                       "tipler": sorted({k["class"] for k in etiketler[g]})})
        if i % 500 == 0:
            print(f"  {i}/{len(secilen)} görüntü işlendi", flush=True)

    (cikis / "data.yaml").write_text(
        f"path: {cikis.as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        "names:\n" + "".join(f"  {i}: {s}\n" for i, s in enumerate(SINIFLAR)), encoding="utf-8")
    (cikis / "KAYNAK.json").write_text(json.dumps({
        "kaynak": "Kaggle a2015003713/militaryaircraftdetectiondataset",
        "lisans": "belirtilmemiş (unknown) - yalnızca kişisel/eğitim amaçlı, yeniden dağıtılmaz",
        "dosyalar": kaynak}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Bitti: {len(kaynak)} görüntü | bölümler {dict(bolum_sayim)} | kutular {dict(sayim)}")


if __name__ == "__main__":
    main()
