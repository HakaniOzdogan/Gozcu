"""Zip'teki etiketleri denetler: (1) tip başına kaç görüntü, örnek dosya adları; (2) farklı sınıfların aynı nesneyi kapladığı kutular."""
import csv
import io
import sys
import zipfile
from collections import defaultdict

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
from askeri_ucak_hazirla import sinif_bul  # noqa: E402

zf = zipfile.ZipFile(sys.argv[1])
incelenecek = sys.argv[2].split(",")
etiketler = defaultdict(list)
for ad in zf.namelist():
    if ad.startswith("dataset/") and ad.endswith(".csv"):
        for s in csv.DictReader(io.StringIO(zf.read(ad).decode("utf-8"))):
            etiketler[s["filename"]].append(s)

for tip in incelenecek:
    g = [f for f, ks in etiketler.items() if any(k["class"] == tip for k in ks)]
    print(f"{tip}: {len(g)} görüntü, örnekler: {g[:3]}")


def iou(a, b):
    ax1, ay1, ax2, ay2 = (float(a[c]) for c in ("xmin", "ymin", "xmax", "ymax"))
    bx1, by1, bx2, by2 = (float(b[c]) for c in ("xmin", "ymin", "xmax", "ymax"))
    iw, ih = max(0, min(ax2, bx2) - max(ax1, bx1)), max(0, min(ay2, by2) - max(ay1, by1))
    i = iw * ih
    return i / ((ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - i)


cakisan = []
for f, ks in etiketler.items():
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            if ks[i]["class"] != ks[j]["class"] and iou(ks[i], ks[j]) > 0.7:
                cakisan.append((f, ks[i]["class"], ks[j]["class"]))
print(f"Farklı tiplerle çift etiketlenmiş nesne: {len(cakisan)} | farklı GÖZCÜ sınıfına düşenler: "
      f"{sum(sinif_bul(a) != sinif_bul(b) for _, a, b in cakisan)}")
for c in cakisan[:8]:
    print("  ", c)
