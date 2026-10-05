"""
Grounding DINO ile kutu önerisi (YOLO-World + v1'in yerine; ilk denetim sayfalarında onlar çoğunlukla yanlıştı).
Yalnızca BENZERSİZ adaylar (kumeler_v2.csv temsilci_aday=1) işlenir → data/havuz/oneriler5/.

    python oneri_gdino.py

Hazır veri setinden gelen insan etiketi varsa (oneriler_tohum, ör. Roboflow füzeleri) füze kutuları ondan alınır;
Grounding DINO o görüntülere yalnızca füze DIŞI hedefleri (uçak/helikopter/İHA) ekler, daha yüksek eşikle.
Çıkış sınıf kimlikleri havuz şemasındadır (0 savas_ucagi→ucak, 1 helikopter, 2 iha, 3 fuze).
"""
import csv
import sys
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

HAVUZ = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz")
CIKIS = HAVUZ / "oneriler5"
TOHUM = HAVUZ / "oneriler_tohum"
MODEL = "IDEA-Research/grounding-dino-base"
METIN = ["missile", "rocket", "airplane", "helicopter", "drone"]
SINIF = {"missile": 3, "rocket": 3, "airplane": 0, "helicopter": 1, "drone": 2}
ESIK = 0.35
ESIK_DIGER_TOHUMLU = 0.45                     # insan etiketli görüntülere eklenecek füze dışı kutular için
METIN_ESIK = 0.25
NMS_IOU = 0.6


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def main():
    with open(HAVUZ / "kumeler_v2.csv", encoding="utf-8") as f:
        adaylar = sorted(r["dosya"] for r in csv.DictReader(f) if r["temsilci_aday"] == "1")
    CIKIS.mkdir(exist_ok=True)
    # Artımlı: önceki turlarda işlenenler atlanır, listeleri korunur (liste.csv'ye eklenir)
    liste = []
    if (CIKIS / "liste.csv").exists():
        with open(CIKIS / "liste.csv", encoding="utf-8") as f:
            liste = [(r["dosya"], int(r["kutu"])) for r in csv.DictReader(f)]
    islenmis = {d for d, _ in liste}
    adaylar = [d for d in adaylar if d not in islenmis]
    print(f"yeni aday {len(adaylar)} (önceden işlenmiş {len(islenmis)})", flush=True)
    proc = AutoProcessor.from_pretrained(MODEL)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(MODEL).to("cuda").eval()
    for i, dosya in enumerate(adaylar, 1):
        img = Image.open(HAVUZ / "images" / dosya).convert("RGB")
        W, H = img.size
        tohum = TOHUM / f"{Path(dosya).stem}.txt"
        satirlar = [l for l in tohum.read_text().splitlines() if l.strip()] if tohum.exists() else []
        tohum_kutu = []
        for l in satirlar:
            _, x, y, w, h = map(float, l.split()[:5])
            tohum_kutu.append(((x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H))
        inp = proc(images=img, text=[METIN], return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = model(**inp)
        r = proc.post_process_grounded_object_detection(out, inp.input_ids, threshold=ESIK,
                                                        text_threshold=METIN_ESIK, target_sizes=[(H, W)])[0]
        adaylar_kutu = []
        for b, s, l in sorted(zip(r["boxes"].tolist(), r["scores"].tolist(), r["text_labels"]), key=lambda t: -t[1]):
            c = SINIF.get(l.strip())
            if c is None:
                continue
            if tohum.exists() and (c == 3 or s < ESIK_DIGER_TOHUMLU):
                continue
            if (b[2] - b[0]) * (b[3] - b[1]) > 0.9 * W * H:            # bütün kareyi kaplayan kutu: neredeyse hep hata
                continue
            if any(iou(b, k) > NMS_IOU for k, _ in adaylar_kutu):       # sınıflar arası çift kutu: en emin olan kalır
                continue
            if any(iou(b, k) > 0.5 for k in tohum_kutu):                 # insan kutusu olan nesneye ikinci kutu ekleme
                continue
            adaylar_kutu.append((b, c))
        for b, c in adaylar_kutu:
            x1, y1, x2, y2 = max(0, b[0]), max(0, b[1]), min(W, b[2]), min(H, b[3])
            satirlar.append(f"{c} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
        if satirlar:
            (CIKIS / f"{Path(dosya).stem}.txt").write_text("\n".join(satirlar))
        liste.append((dosya, len(satirlar)))
        if i % 250 == 0:
            print(f"  {i}/{len(adaylar)} | önerili {sum(1 for _, n in liste if n)}", flush=True)
    with open(CIKIS / "liste.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["no", "dosya", "kutu"])
        w.writerows((n, d, k) for n, (d, k) in enumerate(liste))
    print(f"bitti: {sum(1 for _, n in liste if n)}/{len(liste)} görüntüde öneri")


if __name__ == "__main__":
    main()
