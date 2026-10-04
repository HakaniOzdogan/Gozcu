"""
Bütün kaynakları tek bir aday havuzunda toplar (ortak sınıf şeması, YOLO etiketi, kaynak/lisans kaydı).

Havuz yapısı:
    data/havuz/images/<kaynak>__<kimlik>.jpg
    data/havuz/labels/<kaynak>__<kimlik>.txt     (etiketsiz kaynakta dosya yok)
    data/havuz/kayit.csv                          dosya, kaynak, lisans, siniflar, not

Kullanım:  python havuz_olustur.py <kaynak> [<kaynak> ...]
Kaynaklar: kaggle_askeri, airdefense, openimages, drone, imagenet_missile, seraphim
"""
import csv
import io
import random
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
INDIRME = Path(r"C:\Users\Hakan\gozcu_indirme")
HAVUZ = PROJE / "data" / "havuz"
SINIFLAR = ["savas_ucagi", "helikopter", "iha", "fuze", "diger_ucak"]
UZUN_KENAR = 1280

(HAVUZ / "images").mkdir(parents=True, exist_ok=True)
(HAVUZ / "labels").mkdir(parents=True, exist_ok=True)
KAYIT = HAVUZ / "kayit.csv"


BOZUK = []


def ac(veri: bytes, ad: str) -> Image.Image | None:
    """Bozuk ya da okunamayan görüntüyü atlar ve sayar; tek bir dosya bütün işlemi durdurmasın."""
    try:
        img = Image.open(io.BytesIO(veri))
        img.load()
        return img
    except Exception:
        BOZUK.append(ad)
        return None


def kaydet(ad: str, img: Image.Image, satirlar: list[str] | None, kaynak: str, lisans: str, not_: str = ""):
    """Görüntüyü küçültüp havuza yazar; satirlar None ise etiket dosyası yazılmaz (etiketsiz aday)."""
    img = img.convert("RGB")
    w, h = img.size
    olcek = min(1.0, UZUN_KENAR / max(w, h))
    if olcek < 1:
        img = img.resize((round(w * olcek), round(h * olcek)), Image.LANCZOS)
    img.save(HAVUZ / "images" / f"{ad}.jpg", quality=90)
    if satirlar is not None:
        (HAVUZ / "labels" / f"{ad}.txt").write_text("\n".join(satirlar))
    siniflar = sorted({SINIFLAR[int(s.split()[0])] for s in satirlar}) if satirlar else []
    return [f"{ad}.jpg", kaynak, lisans, "|".join(siniflar), not_]


def kayit_yaz(satirlar: list[list[str]], kaynak: str):
    eski = []
    if KAYIT.exists():
        with open(KAYIT, encoding="utf-8", newline="") as f:
            eski = [r for r in csv.reader(f)][1:]
        eski = [r for r in eski if r[1] != kaynak]          # aynı kaynak yeniden çalıştırılırsa üzerine yaz
    with open(KAYIT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "kaynak", "lisans", "siniflar", "not"])
        w.writerows(eski + satirlar)
    print(f"[{kaynak}] havuza eklenen: {len(satirlar)}")


# ---------------------------------------------------------------- kaynaklar
def kaggle_askeri():
    """Önceden YOLO'ya çevrilmiş askerî uçak alt kümesi (data/askeri_ucak)."""
    kok = PROJE / "data" / "askeri_ucak"
    sonuc = []
    for img_yol in sorted(kok.glob("images/*/*.jpg")):
        lbl = kok / "labels" / img_yol.parent.name / f"{img_yol.stem}.txt"
        satirlar = [l for l in lbl.read_text().splitlines() if l.strip()]
        sonuc.append(kaydet(f"kaggle_askeri__{img_yol.stem[4:]}", Image.open(img_yol), satirlar,
                            "kaggle_askeri", "belirtilmemiş (kişisel/eğitim)"))
    kayit_yaz(sonuc, "kaggle_askeri")


def airdefense():
    """Air Defense (CC0). _aug kopyaları atlanır. Sınıflar: f16, helicopter, quadcopter, rocket."""
    harita = {0: 0, 1: 1, 2: 2, 3: 3}
    zf = zipfile.ZipFile(next((INDIRME / "airdefense").glob("*.zip")))
    adlar = zf.namelist()
    etiket = {Path(x).stem: x for x in adlar if "/labels/" in x and x.endswith(".txt")}
    sonuc = []
    for x in adlar:
        if "/images/" not in x or not x.lower().endswith((".jpg", ".jpeg", ".png")) or "_aug" in x:
            continue
        kok = Path(x).stem
        t = etiket.get(kok)
        satirlar = []
        if t:
            for l in zf.read(t).decode().splitlines():
                p = l.split()
                if len(p) == 5 and int(p[0]) in harita:
                    satirlar.append(" ".join([str(harita[int(p[0])])] + p[1:]))
        if not satirlar:
            continue
        sonuc.append(kaydet(f"airdefense__{kok}", Image.open(io.BytesIO(zf.read(x))), satirlar,
                            "airdefense", "CC0-1.0"))
    kayit_yaz(sonuc, "airdefense")


def openimages(helikopter_sayisi: int = 1200, tohum: int = 42):
    """Open Images: Missile + Rocket (fuze adayı) ve Helicopter. Grup kutusu ya da Airplane içeren görüntüler atlanır."""
    hedef = {"/m/04ylt": (3, "missile"), "/m/09rvcxw": (3, "rocket"), "/m/09ct_": (1, "helicopter")}
    ucak = {l.split(",")[0] for l in (INDIRME / "openimages" / "siniflar.csv").read_text(encoding="utf-8").splitlines()
            if l.split(",")[-1].strip() == "Airplane"}
    dosyalar = {"train": "oidv6-train-annotations-bbox.csv", "validation": "validation-annotations-bbox.csv",
                "test": "test-annotations-bbox.csv"}
    gorseller = {}                                       # (bolum, id) -> {"kutular": [...], "tur": set, "atla": bool}
    for bolum, ad in dosyalar.items():
        with open(INDIRME / "openimages" / ad, newline="") as f:
            for r in csv.DictReader(f):
                m = r["LabelName"]
                if m not in hedef and m not in ucak:
                    continue
                g = gorseller.setdefault((bolum, r["ImageID"]), {"kutular": [], "tur": set(), "atla": False})
                if m in ucak or r["IsGroupOf"] == "1":
                    g["atla"] = True
                    continue
                s, tur = hedef[m]
                x1, x2, y1, y2 = (float(r[k]) for k in ("XMin", "XMax", "YMin", "YMax"))
                g["kutular"].append(f"{s} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}")
                g["tur"].add(tur)
    adaylar = [(k, v) for k, v in gorseller.items() if v["kutular"] and not v["atla"]]
    fuze = [a for a in adaylar if a[1]["tur"] & {"missile", "rocket"}]
    heli = [a for a in adaylar if a[1]["tur"] == {"helicopter"}]
    random.Random(tohum).shuffle(heli)
    secilen = fuze + heli[:helikopter_sayisi]
    print(f"[openimages] füze/roket adayı {len(fuze)}, helikopter {len(heli)} → {len(secilen)} indirilecek")

    def indir(a):
        (bolum, iid), v = a
        try:
            veri = urllib.request.urlopen(
                f"https://open-images-dataset.s3.amazonaws.com/{bolum}/{iid}.jpg", timeout=60).read()
            not_ = "rocket" if v["tur"] == {"rocket"} else ""
            img = ac(veri, iid)
            if img is None:
                return None
            return kaydet(f"openimages__{iid}", img, v["kutular"],
                          "openimages", "CC BY 4.0 (etiket) / CC BY 2.0 (görüntü)", not_)
        except Exception as e:
            print(f"  indirilemedi {iid}: {e}", flush=True)
            return None

    sonuc = []
    with ThreadPoolExecutor(16) as ex:
        for i, r in enumerate(ex.map(indir, secilen), 1):
            if r:
                sonuc.append(r)
            if i % 250 == 0:
                print(f"  {i}/{len(secilen)}", flush=True)
    kayit_yaz(sonuc, "openimages")


def drone():
    """Drone YOLO Detection (CC BY 4.0): amatör drone'lar → iha. Boş etiketli görüntüler alınmaz."""
    zf = zipfile.ZipFile(INDIRME / "drone_sshikamaru" / "drone-yolo-detection.zip")
    adlar = set(zf.namelist())
    sonuc = []
    for x in sorted(adlar):
        if not x.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        t = x.rsplit(".", 1)[0] + ".txt"
        if t not in adlar:
            continue
        satirlar = ["2 " + " ".join(l.split()[1:]) for l in zf.read(t).decode().splitlines() if len(l.split()) == 5]
        if not satirlar:
            continue
        img = ac(zf.read(x), x)
        if img is None:
            continue
        sonuc.append(kaydet(f"drone__{Path(x).stem}", img, satirlar, "drone_sshikamaru", "CC BY 4.0"))
    kayit_yaz(sonuc, "drone_sshikamaru")


def seraphim():
    """Seraphim Drone Detection (CC BY 4.0, 23 kaynaktan derlenmiş, tek sınıf drone → iha).
    Görüntüler batch zip'lerinde, bütün etiketler labels_batch_001.zip'te (aynı sayısal ad). Boş etiketli atlanır.
    Çoğu video karesi olduğundan seçimde yakın-kopya ayıklaması bunları teke indirir."""
    kok = INDIRME / "seraphim"
    lz = zipfile.ZipFile(kok / "labels_batch_001.zip")
    etiket = {Path(x).stem: x for x in lz.namelist() if x.endswith(".txt")}
    sonuc = []
    for zyol in sorted(kok.glob("images_batch_*.zip")):
        zf = zipfile.ZipFile(zyol)
        adlar = [x for x in zf.namelist() if x.lower().endswith((".jpg", ".jpeg", ".png"))]
        for i, x in enumerate(adlar, 1):
            t = etiket.get(Path(x).stem)
            if not t:
                continue
            satirlar = ["2 " + " ".join(l.split()[1:5]) for l in lz.read(t).decode().splitlines() if len(l.split()) >= 5]
            if not satirlar:
                continue
            img = ac(zf.read(x), x)
            if img is None:
                continue
            sonuc.append(kaydet(f"seraphim__{Path(x).stem}", img, satirlar, "seraphim", "CC BY 4.0"))
            if i % 2000 == 0:
                print(f"  {zyol.name}: {i}/{len(adlar)}", flush=True)
    kayit_yaz(sonuc, "seraphim")


def imagenet_missile():
    """ImageNet 'missile' sınıfı: kutu yok → etiketsiz aday (sonra otomatik öneri + gözle doğrulama)."""
    import pyarrow.parquet as pq
    sonuc = []
    for p in sorted((INDIRME / "imagenet_missile").glob("*.parquet")):
        tablo = pq.read_table(p).to_pylist()
        for i, r in enumerate(tablo):
            img = ac(r["image"]["bytes"], f"{p.stem}_{i}")
            if img is None:
                continue
            sonuc.append(kaydet(f"imagenet__{p.stem}_{i:05d}", img, None,
                                "imagenet_missile", "ImageNet kullanım koşulları (araştırma/eğitim)", "etiketsiz"))
    kayit_yaz(sonuc, "imagenet_missile")


if __name__ == "__main__":
    for k in sys.argv[1:]:
        BOZUK.clear()
        globals()[k]()
        if BOZUK:
            print(f"[{k}] okunamayan/bozuk dosya atlandı: {len(BOZUK)} (ör. {BOZUK[:3]})")
