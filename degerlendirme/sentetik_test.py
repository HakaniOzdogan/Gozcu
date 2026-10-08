"""
Hızlı hareket eden hedefte takip ölçümü (sentetik, gerçek konum bilinir).

    python degerlendirme\\sentetik_test.py                      # v2, bütün hızlar, yeni motor vs yalnızca YOLO
    python degerlendirme\\sentetik_test.py --model v1 --hizlar 400,1600 --kaydet

Test setinden bir uçak kırpılır, gökyüzü arka planında zikzak yörüngede (hız sabit, yön sürekli değişir) ve hıza
orantılı hareket bulanıklığıyla 30 FPS oynatılır. Gerçek zaman taklit edilir: sistem bir kareyi işlerken gelen
kareler atlanır (canlı kamerada olduğu gibi), ekranda her an son cevabın kutusu durur.

Ölçütler (her video karesinde, ekrandaki hedef kutusu ile gerçek kutu):
    süreklilik  IoU ≥ 0.3 olan karelerin yüzdesi (ilk kilitten sonra)
    merkez hata ekrandaki kutu merkezinin gerçek merkezden ortalama uzaklığı (kutu boyuna oranla)
    kopma       hedefin ekranda olmadığı ya da yanlış yerde olduğu kesintisiz aralık sayısı
    YOLO/sn     saniyedeki YOLO çağrısı (tam + bölge)
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

KLASOR = Path(__file__).resolve().parent
sys.path.insert(0, str(KLASOR))
from avci_motor import AvciMotor, Ayar, iou, yolo_detektorleri  # noqa: E402

W, H, FPS = 1280, 720, 30


def ucak_kirp(veri: Path, tohum=3, puanla=None, aday=25):
    """Test setinden orta boy, tek uçaklı görüntülerden kenar paylı kırpıntılar; puanla verilirse (kırpıntı → güven)
    modelin sentetik sahnede en emin tanıdığı seçilir (kötü/belirsiz örnek takip ölçümünü bozmasın)."""
    rnd = random.Random(tohum)
    adaylar = []
    etiketler = sorted((veri / "labels" / "test").glob("*.txt"))
    rnd.shuffle(etiketler)
    for e in etiketler:
        satirlar = [s.split() for s in e.read_text().splitlines() if s.strip()]
        if len(satirlar) != 1 or satirlar[0][0] != "0":
            continue
        _, cx, cy, w, h = map(float, satirlar[0])
        if not (0.25 < w < 0.6 and 0.12 < h < 0.5):
            continue
        img = next((p for p in (veri / "images" / "test").glob(e.stem + ".*")), None)
        im = cv2.imread(str(img)) if img else None
        if im is None:
            continue
        ih, iw = im.shape[:2]
        x1, y1 = int((cx - w / 2) * iw), int((cy - h / 2) * ih)
        x2, y2 = int((cx + w / 2) * iw), int((cy + h / 2) * ih)
        pay = 0.08
        px, py = int((x2 - x1) * pay), int((y2 - y1) * pay)
        k = im[max(0, y1 - py):y2 + py, max(0, x1 - px):x2 + px]
        olcek = 170 / max(k.shape[:2])                       # ekranda ~170 px'lik hedef
        k = cv2.resize(k, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA)
        if puanla is None:
            return k, img.name
        adaylar.append((puanla(k), k, img.name))
        if len(adaylar) >= aday:
            break
    if not adaylar:
        raise SystemExit("uygun uçak görüntüsü bulunamadı")
    g, k, ad = max(adaylar, key=lambda x: x[0])
    print(f"hedef seçimi: {len(adaylar)} aday, en iyi güven {g:.2f}", flush=True)
    return k, ad


def arka_plan(tohum=1):
    rnd = np.random.default_rng(tohum)
    y = np.linspace(0, 1, H)[:, None, None]
    gok = (np.array([225, 190, 150]) * (1 - y) + np.array([245, 225, 205]) * y).repeat(W, 1)   # BGR gökyüzü
    bulut = cv2.GaussianBlur(rnd.random((H // 8, W // 8)).astype(np.float32), (0, 0), 3)
    bulut = cv2.resize(bulut, (W, H))[..., None]
    return np.clip(gok + (bulut - 0.5) * 60, 0, 255).astype(np.uint8)


def yorunge(hiz, sure, tohum=0):
    """Sabit hızda, yönü sürekli değişen (zikzak + kavis) yol; ekrandan çıkmaz. Kare başına merkez."""
    rnd = np.random.default_rng(tohum)
    n = int(sure * FPS)
    p = np.array([W * 0.3, H * 0.5])
    aci, donus = 0.0, 0.0
    yol = []
    for i in range(n):
        donus = 0.85 * donus + rnd.normal(0, 0.9) / FPS * 6
        aci += donus / FPS * 4
        adim = np.array([np.cos(aci), np.sin(aci)]) * hiz / FPS
        q = p + adim
        if not (140 < q[0] < W - 140):
            aci = np.pi - aci
        if not (110 < q[1] < H - 110):
            aci = -aci
        p = p + np.array([np.cos(aci), np.sin(aci)]) * hiz / FPS
        yol.append(p.copy())
    return np.array(yol)


def kareler(kirp, yol, hiz):
    gok = arka_plan()
    kh, kw = kirp.shape[:2]
    blur = int(min(31, max(1, hiz / FPS * 0.5))) | 1           # pozlama ~ kare süresinin yarısı
    for i, (cx, cy) in enumerate(yol):
        kare = gok.copy()
        x1, y1 = int(cx - kw / 2), int(cy - kh / 2)
        kare[y1:y1 + kh, x1:x1 + kw] = kirp
        if blur > 1:
            d = yol[min(i + 1, len(yol) - 1)] - yol[max(i - 1, 0)]
            aci = np.degrees(np.arctan2(d[1], d[0]))
            ker = np.zeros((blur, blur), np.float32)
            ker[blur // 2, :] = 1 / blur
            ker = cv2.warpAffine(ker, cv2.getRotationMatrix2D((blur / 2 - .5, blur / 2 - .5), -aci, 1), (blur, blur))
            kare = cv2.filter2D(kare, -1, ker / max(ker.sum(), 1e-6))
        yield kare, (x1, y1, x1 + kw, y1 + kh)


class YalnizYolo:
    """Bugünkü düzen: işlenen her karede tam kare YOLO + ByteTrack, ekranda ilk kilitlenen kimliğin kutusu."""

    def __init__(self, tam_tara, conf):
        self.tam_tara, self.conf, self.hedef = tam_tara, conf, None
        self.sayac = {"tam": 0, "bolge": 0}

    def isle(self, kare, t):
        d = self.tam_tara(kare, self.conf, 0.6)
        self.sayac["tam"] += 1
        if self.hedef is None and d:
            self.hedef = max(d, key=lambda k: k["guven"]).get("id")
        k = next((x for x in d if x.get("id") == self.hedef and x.get("id") is not None), None)
        return {"hedef": k, "durum": "KILITLI" if k else "KAYIP"}


def calistir(sistem, video, gercek_zaman=True, sabit_ms=None):
    """Canlı kamera taklidi: sistem meşgulken gelen kareler atlanır. Dönüş: kare başına ekrandaki kutu."""
    # Ekran tarafı paneldeki "hareket öngörüsü"nü taklit eder (iki düzene de aynı): son iki cevabın kutu merkezinden
    # hız kestirilir, kutu karenin çekildiği andan şimdiye (en çok 600 ms) ileri taşınır.
    ekran, son, serbest, gosterilen = [], None, 0.0, None
    onceki, hiz = None, (0.0, 0.0)
    durumlar = []
    for i, (kare, gt) in enumerate(video):
        t = i / FPS
        if son and son[0] <= t + 1e-9:                      # cevap ekrana ulaştı
            t_kare, h = son[2], son[1]["hedef"]
            gosterilen = ((h["x1"], h["y1"], h["x2"], h["y2"]), t_kare) if h else None
            if gosterilen:
                cx, cy = (h["x1"] + h["x2"]) / 2, (h["y1"] + h["y2"]) / 2
                if onceki and 0 < t_kare - onceki[0] < 1:
                    a = 0.6
                    hiz = (a * (cx - onceki[1]) / (t_kare - onceki[0]) + (1 - a) * hiz[0],
                           a * (cy - onceki[2]) / (t_kare - onceki[0]) + (1 - a) * hiz[1])
                onceki = (t_kare, cx, cy)
            else:
                onceki, hiz = None, (0.0, 0.0)
            son = None
        if t >= serbest:                                     # sistem boşta: bu kareyi al
            s = time.perf_counter()
            c = sistem.isle(kare, t)
            ms = (time.perf_counter() - s) * 1000 if sabit_ms is None else sabit_ms(c)
            serbest = t + ms / 1000 if gercek_zaman else t
            son = (serbest, c, t)
            durumlar.append(c.get("durum"))
        if gosterilen:
            (x1, y1, x2, y2), t_kare = gosterilen
            dt = min(0.6, t - t_kare)
            dx, dy = hiz[0] * dt, hiz[1] * dt
            ekran.append(((x1 + dx, y1 + dy, x2 + dx, y2 + dy), gt))
        else:
            ekran.append((None, gt))
    return ekran, durumlar


def olc(ekran, sure):
    ilk = next((i for i, (k, _) in enumerate(ekran) if k is not None), None)
    if ilk is None:
        return {"sureklilik": 0.0, "merkez_hata": None, "kopma": None, "ilk_kilit_sn": None}
    tutan, hata, kopma, onceki = 0, [], 0, True
    for k, gt in ekran[ilk:]:
        ok = k is not None and iou(k, gt) >= 0.3
        tutan += ok
        if k is not None:
            gx, gy = (gt[0] + gt[2]) / 2, (gt[1] + gt[3]) / 2
            hata.append(np.hypot((k[0] + k[2]) / 2 - gx, (k[1] + k[3]) / 2 - gy) / max(gt[2] - gt[0], gt[3] - gt[1]))
        kopma += onceki and not ok
        onceki = ok
    return {"sureklilik": round(100 * tutan / (len(ekran) - ilk), 1), "merkez_hata": round(float(np.mean(hata)), 3),
            "kopma": int(kopma), "ilk_kilit_sn": round(ilk / FPS, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="v2")
    ap.add_argument("--hizlar", default="150,400,800,1400")
    ap.add_argument("--sure", type=float, default=8)
    ap.add_argument("--kaydet", action="store_true", help="hızlı senaryonun videosunu _gecici/'ye yaz")
    ap.add_argument("--ayar", default="{}", help='motor ayarları, JSON: {"tarama_hz":5}')
    a = ap.parse_args()

    from ultralytics import YOLO
    r = json.loads((KLASOR / "raporlar" / a.model / "rapor.json").read_text(encoding="utf-8"))
    imgsz = r["imgsz"]
    veri = Path(r.get("veri") or KLASOR.parent / "data" / "gozcu_v2")
    if not (veri / "labels").exists():
        veri = KLASOR.parent / "data" / "gozcu_v2"
    secici = YOLO(KLASOR.parent / r["model"])

    def puanla(k):
        kare, gt = next(iter(kareler(k, np.array([[W / 2, H / 2]]), 0)))
        b = secici.predict(kare, imgsz=imgsz, conf=0.05, verbose=False)[0].boxes
        return max((float(c) for c, x in zip(b.conf, b.xyxy.tolist()) if iou(x, gt) > 0.5), default=0.0)

    kirp, kaynak = ucak_kirp(veri, puanla=puanla)
    print(f"model {a.model} ({r.get('mimari')}, {imgsz} px) · hedef görüntü {kaynak} · {kirp.shape[1]}×{kirp.shape[0]} px", flush=True)

    sonuc = {}
    for hiz in map(float, a.hizlar.split(",")):
        yol = yorunge(hiz, a.sure)
        satir = {}
        for ad in ("yalniz_yolo", "motor"):
            iz, tah = YOLO(KLASOR.parent / r["model"]), YOLO(KLASOR.parent / r["model"])
            for m in (iz, tah):
                m.predict(np.zeros((imgsz, imgsz, 3), np.uint8), imgsz=imgsz, half=True, verbose=False)
            tam, bolge = yolo_detektorleri(iz, tah, imgsz)
            bos = np.full((H, W, 3), 200, np.uint8)
            tam(bos, 0.35, 0.6); bolge(bos[:300, :300], 0.25, 0.6, 480)   # ısınma: ilk çağrının CUDA/izleyici kurulumu ölçüme girmesin
            if ad == "motor":
                ayar = Ayar(); ayar.guncelle(json.loads(a.ayar))
                sistem = AvciMotor(tam, bolge, ayar)
            else:
                sistem = YalnizYolo(tam, 0.35)
            ekran, durumlar = calistir(sistem, kareler(kirp, yol, hiz))
            m = olc(ekran, a.sure)
            s = sistem.sayac
            m["yolo_sn"] = round((s["tam"] + s["bolge"]) / a.sure, 1)
            m["islenen_kare"] = len(durumlar)
            m["durumlar"] = {d: durumlar.count(d) for d in dict.fromkeys(durumlar)}
            satir[ad] = m
            print(f"  hız {hiz:>5.0f} px/sn · {ad:<11} süreklilik %{m['sureklilik']:>5} · merkez hata {m['merkez_hata']} · "
                  f"kopma {m['kopma']} · YOLO {m['yolo_sn']}/sn · işlenen kare {m['islenen_kare']}/{len(yol)}" + (f" · {m['durumlar']}" if ad == "motor" else ""), flush=True)
        sonuc[int(hiz)] = satir
        if a.kaydet and hiz == max(map(float, a.hizlar.split(","))):
            (KLASOR / "_gecici").mkdir(exist_ok=True)
            vw = cv2.VideoWriter(str(KLASOR / "_gecici" / f"sentetik_{int(hiz)}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
            for kare, _ in kareler(kirp, yol, hiz):
                vw.write(kare)
            vw.release()
    cikti = KLASOR / "raporlar" / a.model / "takip_testi.json"
    cikti.write_text(json.dumps({"tarih": time.strftime("%Y-%m-%d %H:%M"), "sure_sn": a.sure, "hedef": kaynak,
                                 "ayar": json.loads(a.ayar), "sonuc": sonuc}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("yazıldı:", cikti)


if __name__ == "__main__":
    main()
