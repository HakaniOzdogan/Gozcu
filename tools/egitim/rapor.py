"""Eğitim raporu: son durum + en iyi 5 epoch (mAP50-95'e göre; Ultralytics best.pt ölçütüne en yakın)."""
import csv
import sys
from pathlib import Path

ad = sys.argv[1] if len(sys.argv) > 1 else "gozcu_v2_l960"
yol = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\runs") / ad / "results.csv"
satirlar = [{k.strip(): v.strip() for k, v in r.items()} for r in csv.DictReader(open(yol, encoding="utf-8"))]
if not satirlar:
    sys.exit("henüz epoch yok")
A = {"P": "metrics/precision(B)", "R": "metrics/recall(B)", "mAP50": "metrics/mAP50(B)", "mAP50-95": "metrics/mAP50-95(B)"}


def sat(r):
    return f"{int(float(r['epoch'])):>4} | " + " | ".join(f"{float(r[v]):.3f}" for v in A.values())


son = satirlar[-1]
print(f"son epoch: {int(float(son['epoch']))} | toplam {len(satirlar)}")
print("epoch |   P   |   R   | mAP50 | mAP50-95")
print("SON:  " + sat(son))
eniyi = sorted(satirlar, key=lambda r: float(r[A["mAP50-95"]]), reverse=True)[:5]
print("EN İYİ 5 (mAP50-95):")
for r in eniyi:
    print(sat(r))
ilk = max(satirlar, key=lambda r: float(r[A["mAP50-95"]]))
print(f"en iyiden bu yana {int(float(son['epoch'])) - int(float(ilk['epoch']))} epoch (sabır 30)")
