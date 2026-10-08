"""
Eğitilmiş bir modeli test setinde ölçer ve panelin okuyacağı raporu üretir.

    python degerlendirme\\degerlendir.py runs\\gozcu_v1_n640\\weights\\best.pt --ad v1 --imgsz 640
    python degerlendirme\\degerlendir.py <best.pt> --ad v2 --imgsz 960 --veri data\\gozcu_v2

Çıktı: degerlendirme/raporlar/<ad>/
    rapor.json       metrikler, sınıf tablosu, karışıklık matrisi, sağlamlık, hız, boyut analizi, eğitim eğrisi
    hatalar/*.jpg    en emin yanlış alarmlar, yanlış sınıflar ve kaçırılan nesneler (yeşil = gerçek, kırmızı = tahmin)
    *.png            Ultralytics grafikleri (PR eğrisi vb.)

Sağlamlık testi: test setinin her görüntüsü bozulmuş bir kopyayla (karanlık, bulanık, gürültü, telefon ekranından
çekilmiş gibi …) yeniden ölçülür. Bozulma etiketleri değiştirmez (ayna hariç; orada kutular da çevrilir).
"""
import argparse
import csv
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

PROJE = Path(__file__).resolve().parent.parent
RAPORLAR = Path(__file__).resolve().parent / "raporlar"
GECICI = Path(__file__).resolve().parent / "_gecici"
UZANTI = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
GALERI_ADET = 16


# ---------- bozulmalar ----------
def _jpeg(img, q):
    return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1], cv2.IMREAD_COLOR)


def _hareket(img, k=11):
    ker = np.zeros((k, k), np.float32)
    ker[k // 2, :] = 1.0 / k
    return cv2.filter2D(img, -1, ker)


def _telefon_ekrani(img):
    """Telefon ekranında gösterilen fotoğrafın kamerayla çekilmesi: renk kayması, moire, hafif bulanıklık, sıkıştırma."""
    h, w = img.shape[:2]
    f = img.astype(np.float32)
    f = 255 * (f / 255) ** 0.85                                        # ekran parlaklığı / gama
    f[..., 0] *= 1.08                                                  # mavimsi ekran tonu (BGR)
    yy, xx = np.mgrid[0:h, 0:w]
    moire = np.sin((xx * 0.9 + yy * 0.35) * 0.55) * 10                 # piksel ızgarası girişimi
    f += moire[..., None]
    out = cv2.GaussianBlur(np.clip(f, 0, 255).astype(np.uint8), (3, 3), 0)
    return _jpeg(out, 55)


def _rng_gurultu(img, sigma=18):
    rng = np.random.default_rng(0)
    return np.clip(img.astype(np.float32) + rng.normal(0, sigma, img.shape), 0, 255).astype(np.uint8)


def _dusuk_cozunurluk(img, oran=0.35):
    h, w = img.shape[:2]
    k = cv2.resize(img, (max(1, int(w * oran)), max(1, int(h * oran))), interpolation=cv2.INTER_AREA)
    return cv2.resize(k, (w, h), interpolation=cv2.INTER_LINEAR)


BOZULMALAR = {
    "karanlik":         ("Karanlık (alacakaranlık)", lambda im: cv2.convertScaleAbs(im, alpha=0.45, beta=0)),
    "parlak":           ("Aşırı parlak / güneş", lambda im: cv2.convertScaleAbs(im, alpha=1.4, beta=45)),
    "dusuk_kontrast":   ("Düşük kontrast (sis/pus)", lambda im: cv2.addWeighted(im, 0.45, np.full_like(im, 170), 0.55, 0)),
    "bulanik":          ("Odak bulanıklığı", lambda im: cv2.GaussianBlur(im, (0, 0), 2.5)),
    "hareket":          ("Hareket bulanıklığı", _hareket),
    "gurultu":          ("Sensör gürültüsü", _rng_gurultu),
    "jpeg":             ("Ağır JPEG sıkıştırma", lambda im: _jpeg(im, 15)),
    "dusuk_cozunurluk": ("Düşük çözünürlük (uzak)", _dusuk_cozunurluk),
    "telefon_ekrani":   ("Telefon ekranından çekim", _telefon_ekrani),
    "ayna":             ("Yatay ayna", lambda im: cv2.flip(im, 1)),
}


# ---------- yardımcılar ----------
def veri_yollari(veri: Path):
    """data.yaml'dan test görüntü klasörünü ve sınıf adlarını okur (yaml bağımlılığı olmadan)."""
    satirlar = (veri / "data.yaml").read_text(encoding="utf-8").splitlines()
    kok, test, adlar = veri, None, {}
    for s in satirlar:
        if s.startswith("path:"):
            kok = Path(s.split(":", 1)[1].strip())
        elif s.startswith("test:"):
            test = s.split(":", 1)[1].strip()
        elif s.startswith("  ") and ":" in s:
            i, ad = s.strip().split(":", 1)
            if i.strip().isdigit():
                adlar[int(i)] = ad.strip()
    if not kok.exists():
        kok = veri
    img_dir = kok / (test or "images/test")
    return img_dir, Path(str(img_dir).replace(f"{Path('images')}", "labels", 1)), [adlar[i] for i in sorted(adlar)]


def etiket_oku(yol: Path):
    if not yol.exists():
        return []
    out = []
    for l in yol.read_text().splitlines():
        p = l.split()
        if len(p) >= 5:
            out.append((int(float(p[0])), *map(float, p[1:5])))
    return out


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u > 0 else 0.0


def olc(model, yaml_yolu: Path, imgsz: int, batch: int, cikti: Path | None, adlar):
    r = model.val(data=str(yaml_yolu), split="test", imgsz=imgsz, batch=batch, workers=2, plots=cikti is not None,
                  verbose=False, project=str(cikti.parent if cikti else GECICI / "val"),
                  name=cikti.name if cikti else "x", exist_ok=True)
    ozet = {"precision": float(r.box.mp), "recall": float(r.box.mr), "map50": float(r.box.map50),
            "map50_95": float(r.box.map)}
    siniflar = {}
    for i, c in enumerate(r.box.ap_class_index):
        p, rc, a50, a = (float(x) for x in r.box.class_result(i))
        siniflar[adlar[int(c)]] = {"precision": p, "recall": rc, "map50": a50, "map50_95": a}
    return r, ozet, siniflar


def bozuk_veri_olustur(ad: str, fn, img_dir: Path, lbl_dir: Path) -> Path:
    kok = GECICI / ad
    shutil.rmtree(kok, ignore_errors=True)
    (kok / "images" / "test").mkdir(parents=True)
    (kok / "labels" / "test").mkdir(parents=True)
    for f in sorted(img_dir.iterdir()):
        if f.suffix.lower() not in UZANTI:
            continue
        im = cv2.imread(str(f))
        if im is None:
            continue
        cv2.imwrite(str(kok / "images" / "test" / f"{f.stem}.jpg"), fn(im), [cv2.IMWRITE_JPEG_QUALITY, 95])
        satirlar = []
        for c, x, y, w, h in etiket_oku(lbl_dir / f"{f.stem}.txt"):
            if ad == "ayna":
                x = 1.0 - x
            satirlar.append(f"{c} {x:.6f} {y:.6f} {w:.6f} {h:.6f}")
        (kok / "labels" / "test" / f"{f.stem}.txt").write_text("\n".join(satirlar))
    return kok


def yaml_yaz(kok: Path, adlar) -> Path:
    y = kok / "data.yaml"
    y.write_text(f"path: {kok.as_posix()}\ntrain: images/test\nval: images/test\ntest: images/test\nnames:\n"
                 + "".join(f"  {i}: {s}\n" for i, s in enumerate(adlar)), encoding="utf-8")
    return y


def hata_analizi(model, img_dir: Path, lbl_dir: Path, imgsz: int, adlar, hedef: Path):
    """Tahminleri gerçek kutularla eşleştirir; hata türlerini ve nesne boyutuna göre yakalama oranını çıkarır."""
    yanlis_alarm, yanlis_sinif, kacan = [], [], []
    n = len(adlar)
    km = [[0] * (n + 1) for _ in range(n + 1)]                  # satır = tahmin, sütun = gerçek; son = arka plan
    boyut = {k: {"toplam": 0, "bulunan": 0} for k in ("kucuk", "orta", "buyuk")}
    dosyalar = [f for f in sorted(img_dir.iterdir()) if f.suffix.lower() in UZANTI]
    for f in dosyalar:                 # liste verilirse Ultralytics hepsini tek toplu işte GPU'ya yükler → bellek taşar
        res = model.predict(str(f), imgsz=imgsz, conf=0.25, verbose=False)[0]
        H, W = res.orig_shape
        gt = [(c, (x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H)
              for c, x, y, w, h in etiket_oku(lbl_dir / f"{f.stem}.txt")]
        pr = [(int(c), float(s), *map(float, b)) for c, s, b in
              zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist())]
        pr.sort(key=lambda p: -p[1])
        eslesti, kullanildi, yanlis_eslesen = set(), set(), set()
        for pi, (c, s, *b) in enumerate(pr):                       # 1) doğru sınıf eşleşmesi
            en, ej = 0.5, None
            for gi, g in enumerate(gt):
                if gi not in eslesti and g[0] == c and (v := iou(b, g[1:])) >= en:
                    en, ej = v, gi
            if ej is not None:
                eslesti.add(ej)
                kullanildi.add(pi)
        for pi, (c, s, *b) in enumerate(pr):                       # 2) kalan tahminler: yanlış sınıf mı, boşluk mu
            if pi in kullanildi:
                continue
            en, ej = 0.5, None
            for gi, g in enumerate(gt):
                if (v := iou(b, g[1:])) >= en:
                    en, ej = v, gi
            kayit = {"dosya": f.name, "tahmin": adlar[c], "guven": round(s, 3), "kutu": b}
            if ej is not None:
                if gt[ej][0] != c and ej not in eslesti and ej not in yanlis_eslesen:
                    kayit["gercek"] = adlar[gt[ej][0]]
                    yanlis_sinif.append(kayit)
                    yanlis_eslesen.add(ej)
                    km[c][gt[ej][0]] += 1
                # aynı nesneye ikinci kutu (çift tespit) matrise yazılmaz
            else:
                yanlis_alarm.append(kayit)
                km[c][n] += 1
        tahmin_kutulari = [p[2:] for p in pr]
        for gi, (c, *b) in enumerate(gt):
            kenar = ((b[2] - b[0]) * (b[3] - b[1])) ** 0.5 * imgsz / max(H, W)   # model girişindeki piksel boyu
            k = "kucuk" if kenar < 32 else "orta" if kenar < 96 else "buyuk"
            boyut[k]["toplam"] += 1
            if gi in eslesti:
                boyut[k]["bulunan"] += 1
                km[c][c] += 1
            elif gi in yanlis_eslesen:
                pass
            elif not any(iou(b, t) >= 0.5 for t in tahmin_kutulari):
                kacan.append({"dosya": f.name, "gercek": adlar[c], "kutu": b, "boyut_px": round(kenar)})
                km[n][c] += 1
    yanlis_alarm.sort(key=lambda k: -k["guven"])
    yanlis_sinif.sort(key=lambda k: -k["guven"])
    kacan.sort(key=lambda k: -k["boyut_px"])                     # en göze batan: büyük ama kaçırılan
    galeri = {}
    (hedef / "hatalar").mkdir(parents=True, exist_ok=True)
    for tur, liste in (("yanlis_alarm", yanlis_alarm), ("yanlis_sinif", yanlis_sinif), ("kacan", kacan)):
        galeri[tur] = []
        for i, k in enumerate(liste[:GALERI_ADET]):
            im = cv2.imread(str(img_dir / k["dosya"]))
            for c, x, y, w, h in etiket_oku(lbl_dir / f"{Path(k['dosya']).stem}.txt"):
                H, W = im.shape[:2]
                cv2.rectangle(im, (int((x - w / 2) * W), int((y - h / 2) * H)),
                              (int((x + w / 2) * W), int((y + h / 2) * H)), (60, 180, 60), 3)
            if "tahmin" in k:
                b = [int(v) for v in k["kutu"]]
                cv2.rectangle(im, (b[0], b[1]), (b[2], b[3]), (40, 40, 220), 3)
            else:
                b = [int(v) for v in k["kutu"]]
                cv2.rectangle(im, (b[0], b[1]), (b[2], b[3]), (0, 200, 255), 4)
            olcek = 640 / max(im.shape[:2])
            if olcek < 1:
                im = cv2.resize(im, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA)
            ad = f"{tur}_{i:02d}.jpg"
            cv2.imwrite(str(hedef / "hatalar" / ad), im, [cv2.IMWRITE_JPEG_QUALITY, 85])
            galeri[tur].append({**{a: v for a, v in k.items() if a != "kutu"}, "resim": f"hatalar/{ad}"})
    return {"sayilar": {"yanlis_alarm": len(yanlis_alarm), "yanlis_sinif": len(yanlis_sinif), "kacan": len(kacan)},
            "boyut": boyut, "galeri": galeri, "goruntu": len(dosyalar), "karisiklik": km}


def hiz_testi(model, img_dir: Path, imgsz: int, cihaz: str, adet: int = 40):
    dosyalar = [str(f) for f in sorted(img_dir.iterdir()) if f.suffix.lower() in UZANTI][:adet]
    for f in dosyalar[:5]:
        model.predict(f, imgsz=imgsz, device=cihaz, verbose=False)
    sureler = []
    for f in dosyalar:
        r = model.predict(f, imgsz=imgsz, device=cihaz, verbose=False)[0]
        sureler.append(sum(r.speed.values()))
    ms = float(np.median(sureler))
    return {"cihaz": cihaz, "ms": round(ms, 1), "fps": round(1000 / ms, 1)}


def egitim_egrisi(run_dir: Path):
    rc = run_dir / "results.csv"
    if not rc.exists():
        return None
    satirlar = list(csv.DictReader(open(rc, encoding="utf-8")))
    al = lambda k: [round(float(r[k]), 4) for r in satirlar]
    return {"epoch": [int(float(r["epoch"])) for r in satirlar], "map50": al("metrics/mAP50(B)"),
            "map50_95": al("metrics/mAP50-95(B)"), "precision": al("metrics/precision(B)"),
            "recall": al("metrics/recall(B)"), "train_box": al("train/box_loss"), "val_box": al("val/box_loss")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ölçülecek ağırlık dosyası (best.pt)")
    ap.add_argument("--ad", required=True, help="rapor adı, örn. v1")
    ap.add_argument("--veri", default="data/gozcu_v1")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--aciklama", default="")
    ap.add_argument("--sagliksiz", action="store_true", help="sağlamlık testini atla (hızlı)")
    a = ap.parse_args()

    model_yolu = (PROJE / a.model).resolve() if not Path(a.model).is_absolute() else Path(a.model)
    veri = PROJE / a.veri
    img_dir, lbl_dir, adlar = veri_yollari(veri)
    hedef = RAPORLAR / a.ad
    shutil.rmtree(hedef, ignore_errors=True)
    hedef.mkdir(parents=True)
    model = YOLO(str(model_yolu))
    t0 = time.time()

    print("1/5 test seti ölçülüyor…", flush=True)
    r, ozet, siniflar = olc(model, veri / "data.yaml", a.imgsz, a.batch, hedef / "_ultralytics", adlar)
    for f in ("BoxPR_curve.png", "BoxF1_curve.png", "confusion_matrix_normalized.png"):
        if (hedef / "_ultralytics" / f).exists():
            shutil.copy(hedef / "_ultralytics" / f, hedef / f)
    shutil.rmtree(hedef / "_ultralytics", ignore_errors=True)

    print("2/5 hata analizi…", flush=True)
    hatalar = hata_analizi(model, img_dir, lbl_dir, a.imgsz, adlar, hedef)

    saglamlik = {}
    if not a.sagliksiz:
        for i, (ad, (etiket, fn)) in enumerate(BOZULMALAR.items(), 1):
            print(f"3/5 sağlamlık {i}/{len(BOZULMALAR)}: {etiket}", flush=True)
            kok = bozuk_veri_olustur(ad, fn, img_dir, lbl_dir)
            _, o, s = olc(model, yaml_yaz(kok, adlar), a.imgsz, a.batch, None, adlar)
            saglamlik[ad] = {"etiket": etiket, **o, "sinif_map50_95": {k: v["map50_95"] for k, v in s.items()},
                             "korunma": o["map50_95"] / ozet["map50_95"] if ozet["map50_95"] else 0}
            shutil.rmtree(kok, ignore_errors=True)
        ornek = next(f for f in sorted(img_dir.iterdir()) if f.suffix.lower() in UZANTI)
        im = cv2.imread(str(ornek))
        (hedef / "bozulma").mkdir()
        cv2.imwrite(str(hedef / "bozulma" / "orijinal.jpg"), cv2.resize(im, (320, int(320 * im.shape[0] / im.shape[1]))))
        for ad, (_, fn) in BOZULMALAR.items():
            b = fn(im)
            cv2.imwrite(str(hedef / "bozulma" / f"{ad}.jpg"), cv2.resize(b, (320, int(320 * b.shape[0] / b.shape[1]))))
        shutil.rmtree(GECICI, ignore_errors=True)

    print("4/5 hız testi…", flush=True)
    import torch
    hiz = [hiz_testi(model, img_dir, a.imgsz, "0")] if torch.cuda.is_available() else []
    hiz.append(hiz_testi(model, img_dir, a.imgsz, "cpu", adet=20))
    gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None

    print("5/5 rapor yazılıyor…", flush=True)
    # v1: runs/<ad>/weights/best.pt · v2 (Colab'dan indirilen): runs/<ad>/best.pt
    run_dir = model_yolu.parent if (model_yolu.parent / "results.csv").exists() else model_yolu.parent.parent
    rapor = {
        "ad": a.ad, "aciklama": a.aciklama, "tarih": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "model": str(model_yolu.relative_to(PROJE) if model_yolu.is_relative_to(PROJE) else model_yolu), "model_mb": round(model_yolu.stat().st_size / 1e6, 1),
        "mimari": Path(str(model.model.yaml.get("yaml_file", "?"))).stem,   # train_args.model devamda last.pt olur
        "imgsz": a.imgsz, "veri": a.veri, "test_goruntu": hatalar["goruntu"],
        "sinif_adlari": adlar, "ozet": ozet, "siniflar": siniflar,
        "karisiklik": hatalar.pop("karisiklik"), "hatalar": hatalar, "saglamlik": saglamlik,
        "hiz": hiz, "gpu": gpu, "egitim": egitim_egrisi(run_dir),
        "sure_dk": round((time.time() - t0) / 60, 1),
    }
    (hedef / "rapor.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"BITTI: {hedef / 'rapor.json'}  ({rapor['sure_dk']} dk)")


if __name__ == "__main__":
    main()
