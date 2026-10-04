"""
Etiketsiz havuz görüntülerine açık sözlüklü tespit modeliyle (YOLO-World) kutu önerir.
Öneriler doğrudan etiket sayılmaz: data/havuz/oneriler/ altına yazılır ve gözle doğrulanmadan havuza girmez.

    python otomatik_kutu.py oner                 # öneri üret
    python otomatik_kutu.py sayfa <bas> <adet>   # numaralı doğrulama sayfası (kutular çizili)
    python otomatik_kutu.py onayla <reddedilen_numaralar_dosyası>   # reddedilmeyen önerileri havuza etiket olarak kopyala

Turlar (OTOMATIK_KUTU_TUR): 1 = ilk tur; 2 = ilk turda önerisi çıkmayanlar, düşük eşik; başka herhangi bir ad
(örn. 3) = havuzdaki şu anki 'etiketsiz' görüntüler için yeni tur, kendi klasöründe (önceki turların listesi korunur).
Füze kutularını YOLO-World önerir; aynı görüntüdeki uçak/helikopter/İHA'yı v1 modeli önerir. Böylece füzenin
yanındaki başka hedef etiketsiz kalmaz (v1'de "etiketi unutulmuş nesne" yanlış alarmların büyük kaynağıydı).
"""
import csv
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import os

HAVUZ = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz")
# İkinci tur: OTOMATIK_KUTU_TUR=2 → ayrı klasör, düşük eşik, yalnızca ilk turda önerisi çıkmayanlar
TUR = os.environ.get("OTOMATIK_KUTU_TUR", "1")
ONERI = HAVUZ / ("oneriler" if TUR == "1" else f"oneriler{TUR}")
FUZE = 3
MIN_GUVEN = 0.05 if TUR == "2" else 0.15
SINIFLAR = ["savas_ucagi", "helikopter", "iha", "fuze", "diger_ucak"]
V1 = HAVUZ.parent.parent / "runs" / "gozcu_v1_n640" / "weights" / "best.pt"
DIGER_GUVEN = 0.4
TOHUM = HAVUZ / "oneriler_tohum"          # hazır veri setlerinden gelen (denetlenecek) kutular, bkz. roboflow_fuze.py
RENK = {0: "#2a78d6", 1: "#eb6834", 2: "#1baf7a", 3: "red", 4: "#e87ba4"}


def etiketsizler() -> list[str]:
    with open(HAVUZ / "kayit.csv", encoding="utf-8", newline="") as f:
        kayit = list(csv.DictReader(f))
    if TUR != "2":
        return [r["dosya"] for r in kayit if r["not"] == "etiketsiz"]
    # 2. tur: ilk turda hiç önerisi çıkmamış (reddedilmiş değil, öneri yok) görüntüler
    with open(HAVUZ / "oneriler" / "liste.csv", encoding="utf-8", newline="") as f:
        oneri_yok = {r["dosya"] for r in csv.DictReader(f) if int(r["kutu"]) == 0}
    return [r["dosya"] for r in kayit if r["dosya"] in oneri_yok]


def oner():
    from ultralytics import YOLOWorld

    model = YOLOWorld("yolov8l-worldv2.pt")
    model.set_classes(["missile", "rocket"])
    from ultralytics import YOLO
    v1 = YOLO(str(V1)) if TUR not in ("1", "2") else None    # ilk iki tur geriye dönük aynı kalsın
    ONERI.mkdir(exist_ok=True)
    liste = []
    for i, ad in enumerate(etiketsizler(), 1):
        satirlar, en_iyi = [], 0.0
        tohum = TOHUM / f"{Path(ad).stem}.txt"
        if tohum.exists():                                # hazır veri setinin kendi (insan) kutuları
            satirlar = [l for l in tohum.read_text().splitlines() if l.strip()]
            en_iyi = 1.0
        else:
            sonuc = model.predict(HAVUZ / "images" / ad, conf=MIN_GUVEN, verbose=False)[0]
            for xywhn, c in zip(sonuc.boxes.xywhn.tolist(), sonuc.boxes.conf.tolist()):
                if c >= MIN_GUVEN:
                    satirlar.append(f"{FUZE} " + " ".join(f"{v:.6f}" for v in xywhn))
                    en_iyi = max(en_iyi, c)
        if v1 is not None:
            d = v1.predict(HAVUZ / "images" / ad, conf=DIGER_GUVEN, verbose=False)[0].boxes
            for xywhn, c in zip(d.xywhn.tolist(), d.cls.tolist()):
                if int(c) != FUZE:
                    satirlar.append(f"{int(c)} " + " ".join(f"{v:.6f}" for v in xywhn))
        if satirlar:
            (ONERI / f"{Path(ad).stem}.txt").write_text("\n".join(satirlar))
        liste.append((ad, len(satirlar), round(en_iyi, 3)))
        if i % 200 == 0:
            print(f"  {i}", flush=True)
    with open(ONERI / "liste.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["no", "dosya", "kutu", "en_iyi_guven"])
        w.writerows((n, *r) for n, r in enumerate(liste))
    print(f"öneri: {sum(1 for r in liste if r[1])}/{len(liste)} görüntüde en az bir kutu")


def sayfa(bas: int, adet: int):
    with open(ONERI / "liste.csv", encoding="utf-8", newline="") as f:
        satirlar = [r for r in csv.DictReader(f) if int(r["kutu"]) > 0]
    secim = satirlar[bas:bas + adet]
    W, H, KOL = 300, 225, 8
    tuval = Image.new("RGB", (W * KOL, H * ((len(secim) + KOL - 1) // KOL)), "white")
    for k, r in enumerate(secim):
        img = Image.open(HAVUZ / "images" / r["dosya"]).convert("RGB")
        iw, ih = img.size
        d = ImageDraw.Draw(img)
        for l in (ONERI / f"{Path(r['dosya']).stem}.txt").read_text().splitlines():
            c, x, y, w, h = map(float, l.split())
            x1, y1 = (x - w / 2) * iw, (y - h / 2) * ih
            d.rectangle([x1, y1, (x + w / 2) * iw, (y + h / 2) * ih], outline=RENK[int(c)], width=max(3, iw // 150))
            if int(c) != FUZE:                                  # füze dışı sınıflar adıyla yazılır
                d.text((x1 + 4, y1 + 2), SINIFLAR[int(c)], fill=RENK[int(c)])
        img.thumbnail((W, H - 14))
        tuval.paste(img, ((k % KOL) * W, (k // KOL) * H + 14))
        ImageDraw.Draw(tuval).text(((k % KOL) * W + 3, (k // KOL) * H), f"#{r['no']}  g={r['en_iyi_guven']}",
                                   fill="black")
    cikis = ONERI / f"sayfa_{bas:04d}.jpg"
    tuval.save(cikis, quality=85)
    print(f"{cikis} ({len(secim)} görüntü)")


def onayla(red_dosyasi: str):
    red = {int(x) for x in Path(red_dosyasi).read_text().split() if x.strip().isdigit()}
    with open(ONERI / "liste.csv", encoding="utf-8", newline="") as f:
        satirlar = list(csv.DictReader(f))
    kabul = 0
    for r in satirlar:
        if int(r["kutu"]) > 0 and int(r["no"]) not in red:
            shutil.copy(ONERI / f"{Path(r['dosya']).stem}.txt", HAVUZ / "labels" / f"{Path(r['dosya']).stem}.txt")
            kabul += 1
    # kayit.csv'de durumları güncelle
    durum = {r["dosya"]: ("dogrulandi" if int(r["kutu"]) > 0 and int(r["no"]) not in red else "reddedildi")
             for r in satirlar}
    with open(HAVUZ / "kayit.csv", encoding="utf-8", newline="") as f:
        kayit = list(csv.DictReader(f))
    for r in kayit:
        if r["dosya"] in durum:
            r["not"] = durum[r["dosya"]]
            if durum[r["dosya"]] == "dogrulandi":
                etiket = (HAVUZ / "labels" / f"{Path(r['dosya']).stem}.txt").read_text().splitlines()
                r["siniflar"] = "|".join(sorted({SINIFLAR[int(l.split()[0])] for l in etiket if l.strip()},
                                                key=SINIFLAR.index))
            else:
                r["siniflar"] = ""
    with open(HAVUZ / "kayit.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=kayit[0].keys())
        w.writeheader()
        w.writerows(kayit)
    print(f"kabul: {kabul} | reddedilen/öneri yok: {len(satirlar) - kabul}")


if __name__ == "__main__":
    k = sys.argv[1]
    if k == "oner":
        oner()
    elif k == "sayfa":
        sayfa(int(sys.argv[2]), int(sys.argv[3]))
    elif k == "onayla":
        onayla(sys.argv[2])
