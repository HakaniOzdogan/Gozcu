"""
Roboflow Universe'teki füze veri setlerini havuza 'etiketsiz aday' olarak ekler; veri setinin kendi kutuları
gözle denetlenecek ÖNERİ olarak saklanır (data/havuz/oneriler_tohum/), doğrudan etiket sayılmaz.

    python roboflow_fuze.py                       # SETLER'in tamamı, kayit.csv'ye yazar
    python roboflow_fuze.py --ek rf_armament ...  # yalnızca verilen setler; satırlar data/havuz/kayit_bekleyen/'e
                                                  # (başka indirmeler kayit.csv'ye yazarken çakışmasın; sonra
                                                  #  kayit_birlestir.py ile eklenir)

İki durum:
  * Dışa aktarım gerilmemişse (ör. my-missile-project v4): dışa aktarımdaki görüntü zaten orijinal, doğrudan alınır.
  * Dışa aktarım 640x640'a GERİLMİŞSE (en-boy oranı bozuk; ör. karthii v1): orijinal yüklemeler indirilir,
    640x640'a gerilip pHash ile dışa aktarım görüntüsüne eşlenir; etiket dışa aktarımdan alınır (YOLO etiketi
    normalize olduğundan germe etiketi değiştirmez). Dosya ADIYLA eşleştirme yapılamaz: birleştirilmiş setlerde
    'youtube-11.jpg' gibi adlar onlarca farklı görüntüde geçiyor.

API anahtarı: C:\\Users\\Hakan\\.roboflow\\api_key.txt (ekrana/loga yazılmaz).
"""
import csv
import io
import json
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
HAVUZ = PROJE / "data" / "havuz"
TOHUM = HAVUZ / "oneriler_tohum"
ISCI = Path(r"C:\Users\Hakan\gozcu_indirme\roboflow")
ANAHTAR = (Path.home() / ".roboflow" / "api_key.txt").read_text().strip()
API = "https://api.roboflow.com"
UZUN_KENAR = 1280
FUZE = 3
ESLESME_ESIGI = 6
# (çalışma alanı, proje, sürüm, kısa ad, lisans/atıf, dışa aktarım gerilmiş mi)
# sürüm None → en son sürüm; gerilmiş None → sürümün ön-işleme ayarından ("Stretch to") algılanır
SETLER = [
    ("karthii", "missile-detction", 1, "rf_karthii",
     "CC BY 4.0 — karthii/missile-detction (Roboflow Universe)", True),
    ("missile-rf5nk", "my-missile-project-kgijm", 4, "rf_mmp",
     "CC BY 4.0 — missile-rf5nk/my-missile-project (Roboflow Universe)", False),
    # 2. tur (kaynak araştırması 2026-10-04): stok/CGI ve döndürülmüş kopya çok → denetim + varyantlı pHash şart
    ("baba1989", "armament", None, "rf_armament", "CC BY 4.0 — baba1989/armament (Roboflow Universe)", None),
    ("capstone2025-mifho", "military-base-object-detection", None, "rf_milbase",
     "MIT — capstone2025-mifho/military-base-object-detection (Roboflow Universe)", None),
    ("sanket-gurav-wdafl", "missile-detection-gzysv", None, "rf_sanket",
     "CC BY 4.0 — sanket-gurav-wdafl/missile-detection-gzysv (Roboflow Universe)", None),
    # 3. tur (05/10): KAYNAK_RAPORU.md A bölümünün kalan orta/düşük öncelikli setleri; augment kardeşleri
    # rf_orijinal.py ile tek kümeye bağlanır
    ("nandini-verma-pjadq", "multiclass-missile", None, "rf_ncmulti",
     "CC BY 4.0 — nandini-verma-pjadq/multiclass-missile (Roboflow Universe)", None),
    ("nandini-verma-pjadq", "missile-detection-kj6oz", None, "rf_nmissile",
     "CC BY 4.0 — nandini-verma-pjadq/missile-detection-kj6oz (Roboflow Universe)", None),
    ("missile-woz0p", "missile-subset", None, "rf_msubset",
     "CC BY 4.0 — missile-woz0p/missile-subset (Roboflow Universe)", None),
    ("nourelnouda", "military-object-detection-final-t1nqz", None, "rf_milobj",
     "CC BY 4.0 — nourelnouda/military-object-detection-final (Roboflow Universe)", None),
    ("test-ffgli", "test-4o6fw", None, "rf_muhimmat",
     "CC BY 4.0 — test-ffgli/test-4o6fw (Roboflow Universe)", None),
    ("trainingmodel-qjgqn", "florencia-project", None, "rf_floren",
     "CC BY 4.0 — trainingmodel-qjgqn/florencia-project (Roboflow Universe)", None),
]
# Veri setinin sınıf adı (küçük harf) → havuz sınıfı (0 uçak, 1 helikopter, 2 iha, 3 füze). Listede olmayan
# sınıflar (asker, tüfek, kara aracı...) atılır. Tek konulu füze setlerinde bütün sınıflar füzedir.
SINIF_HARITA = {"missile": 3, "rocket": 3, "missilerotation": 3, "ten-lua": 3, "agm-65": 3, "aim-54": 3,
                "aircraft": 0, "airplane": 0, "plane": 0, "jet": 0, "fighter": 0,
                "helicopter": 1, "drone": 2, "uav": 2}
COK_SINIFLI = {"rf_milbase", "rf_ncmulti", "rf_milobj", "rf_muhimmat", "rf_floren"}


def _get(url: str, ikili=False):
    for deneme in range(5):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                v = r.read()
            return v if ikili else json.loads(v)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                time.sleep(10 * (deneme + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}") from None          # URL'yi (anahtarı) hataya yazma
        except Exception:
            time.sleep(10)
    raise RuntimeError("istek başarısız")


def gorsel_listesi(ws: str, pr: str) -> list:
    """Bütün görseller: [(owner, id), ...]. REST arama sayfalı."""
    out, ofs = [], 0
    while True:
        req = urllib.request.Request(f"{API}/{ws}/{pr}/search?api_key={ANAHTAR}", method="POST",
                                     data=json.dumps({"offset": ofs, "limit": 250,
                                                      "fields": ["id", "owner"]}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            v = json.loads(r.read())
        out += [(x["owner"], x["id"]) for x in v["results"]]
        ofs += len(v["results"])
        if not v["results"] or ofs >= v["total"]:
            return out
        time.sleep(0.3)


def _kucult_kaydet(img: Image.Image, yol: Path):
    img = img.convert("RGB")
    o = min(1.0, UZUN_KENAR / max(img.size))
    if o < 1:
        img = img.resize((round(img.width * o), round(img.height * o)), Image.LANCZOS)
    img.save(yol, quality=90)


_HARITA: dict[int, int] = {}          # geçerli setin sınıf no → havuz sınıfı (isle() doldurur)


def _kutular(metin: str) -> list[str]:
    """Poligon/segment satırları atlanır; haritada olmayan sınıflar atılır."""
    out = []
    for l in metin.splitlines():
        p = l.split()
        if len(p) == 5 and int(p[0]) in _HARITA:
            out.append(f"{_HARITA[int(p[0])]} " + " ".join(p[1:5]))
    return out


def _harita_kur(zf: zipfile.ZipFile, kisa: str):
    """data.yaml'daki sınıf adlarından eşleme. Tek konulu setlerde her sınıf füze."""
    yaml = next((x for x in zf.namelist() if x.endswith("data.yaml")), None)
    adlar = []
    if yaml:
        metin = zf.read(yaml).decode("utf-8", "ignore")
        i = metin.find("names:")
        satir = metin[i:].split(chr(10))[0]
        if "[" in satir:                                  # names: ['a', 'b']
            adlar = [x.strip().strip("'\"") for x in satir.split("[", 1)[1].rsplit("]", 1)[0].split(",")]
        else:                                             # names: altında "  0: a" satırları
            for l in metin[i:].split(chr(10))[1:]:
                if ":" not in l or not l.startswith(" "):
                    break
                adlar.append(l.split(":", 1)[1].strip().strip("'\""))
    _HARITA.clear()
    for i, ad in enumerate(adlar):
        c = SINIF_HARITA.get(ad.lower().strip()) if kisa in COK_SINIFLI else FUZE
        if c is not None:
            _HARITA[i] = c
    if not adlar:                                         # data.yaml yoksa eski davranış: hepsi füze
        _HARITA.update({i: FUZE for i in range(100)})
    print(f"[{kisa}] sınıflar {adlar} → eşleme {_HARITA}", flush=True)


def surum_bilgisi(ws, pr, surum):
    """(sürüm no, gerilmiş mi): en son sürüm ve 'Stretch to' ön-işlemesi API'den."""
    v = _get(f"{API}/{ws}/{pr}?api_key={ANAHTAR}")["versions"]
    v = sorted(v, key=lambda x: int(x["id"].split("/")[-1]), reverse=True)
    sec = next(x for x in v if surum is None or int(x["id"].split("/")[-1]) == surum)
    boy = (sec.get("preprocessing") or {}).get("resize") or {}
    return int(sec["id"].split("/")[-1]), "stretch" in str(boy.get("format", "")).lower()


def _ciftler(zf: zipfile.ZipFile):
    adlar = set(zf.namelist())
    for x in sorted(adlar):
        if "/images/" in x and x.lower().endswith((".jpg", ".jpeg", ".png")):
            e = x.replace("/images/", "/labels/").rsplit(".", 1)[0] + ".txt"
            yield x, (_kutular(zf.read(e).decode()) if e in adlar else [])


def isle(ws, pr, surum, kisa, lisans, gerilmis):
    ISCI.mkdir(parents=True, exist_ok=True)
    if surum is None or gerilmis is None:
        s_no, s_ger = surum_bilgisi(ws, pr, surum)
        surum = surum or s_no
        gerilmis = s_ger if gerilmis is None else gerilmis
        print(f"[{kisa}] sürüm {surum}, dışa aktarım gerilmiş: {gerilmis}", flush=True)
    zyol = ISCI / f"{kisa}_v{surum}.zip"
    if not zyol.exists():
        for _ in range(60):                         # dışa aktarım ilk istekte hazırlanıyor olabilir: hazır olana dek bekle
            cevap = _get(f"{API}/{ws}/{pr}/{surum}/yolov11?api_key={ANAHTAR}")
            if "export" in cevap:
                break
            time.sleep(30)
        link = cevap["export"]["link"]
        zyol.write_bytes(_get(link, ikili=True))
    zf = zipfile.ZipFile(zyol)
    _harita_kur(zf, kisa)
    satirlar, bos = [], 0

    if not gerilmis:
        for x, kutu in _ciftler(zf):
            if not kutu:
                bos += 1
                continue
            ad = f"{kisa}__{Path(x).stem.split('.rf.')[-1][:16]}"     # Roboflow'un benzersiz özeti
            if not (HAVUZ / "images" / f"{ad}.jpg").exists():
                _kucult_kaydet(Image.open(io.BytesIO(zf.read(x))), HAVUZ / "images" / f"{ad}.jpg")
            (TOHUM / f"{ad}.txt").write_text("\n".join(kutu))
            satirlar.append([f"{ad}.jpg", kisa, lisans, "", "etiketsiz"])
        print(f"[{kisa}] eklenen {len(satirlar)} | boş etiket {bos}", flush=True)
        return satirlar

    # 1) orijinalleri indir (id ile adlandırılır, yeniden çalıştırmada atlanır) ve gerilmiş hâlinin izini al
    liste = gorsel_listesi(ws, pr)
    print(f"[{kisa}] Roboflow listesi {len(liste)} görsel", flush=True)

    def indir(oi):
        owner, iid = oi
        yol = HAVUZ / "images" / f"{kisa}__{iid}.jpg"
        try:
            if not yol.exists():
                img = Image.open(io.BytesIO(_get(f"https://source.roboflow.com/{owner}/{iid}/original.jpg",
                                                 ikili=True)))
                img.load()
                _kucult_kaydet(img, yol)
            return iid, int(str(imagehash.phash(Image.open(yol).convert("L").resize((640, 640)))), 16)
        except Exception:
            return iid, None

    with ThreadPoolExecutor(8) as ex:
        orj = list(ex.map(indir, liste))
    hata = sum(1 for _, h in orj if h is None)
    orj = [(i, h) for i, h in orj if h is not None]
    oh = np.array([h for _, h in orj], np.uint64)
    print(f"[{kisa}] orijinal hazır: {len(orj)} | hata {hata}", flush=True)

    # 2) her dışa aktarım görüntüsünü en yakın orijinale eşle
    kullanildi, uzak, cift = set(), 0, 0
    for x, kutu in _ciftler(zf):
        if not kutu:
            bos += 1
            continue
        h = np.uint64(int(str(imagehash.phash(Image.open(io.BytesIO(zf.read(x))).convert("L"))), 16))
        mes = np.bitwise_count(oh ^ h)
        j = int(mes.argmin())
        if mes[j] > ESLESME_ESIGI:                    # emin olunmayan eşleşme alınmaz
            uzak += 1
            continue
        iid = orj[j][0]
        if iid in kullanildi:                         # aynı orijinale ikinci dışa aktarım (kopya): atla
            cift += 1
            continue
        kullanildi.add(iid)
        ad = f"{kisa}__{iid}"
        (TOHUM / f"{ad}.txt").write_text("\n".join(kutu))
        satirlar.append([f"{ad}.jpg", kisa, lisans, "", "etiketsiz"])
    # eşleşmeyen orijinaller havuzda etiketsiz kalmasın
    sil = 0
    for iid, _ in orj:
        if iid not in kullanildi:
            (HAVUZ / "images" / f"{kisa}__{iid}.jpg").unlink(missing_ok=True)
            (TOHUM / f"{kisa}__{iid}.txt").unlink(missing_ok=True)
            sil += 1
    print(f"[{kisa}] eşlenen {len(satirlar)} | emin olunmayan {uzak} | aynı orijinal {cift} | boş etiket {bos} | "
          f"eşsiz orijinal silindi {sil}", flush=True)
    return satirlar


def main():
    import sys
    TOHUM.mkdir(parents=True, exist_ok=True)
    ek = sys.argv[1:] and sys.argv[1] == "--ek"
    secili = set(sys.argv[2:]) if ek else None
    yeni = []
    for s in SETLER:
        if secili is None or s[3] in secili:
            yeni += isle(*s)
    if ek:
        bekleyen = HAVUZ / "kayit_bekleyen"
        bekleyen.mkdir(exist_ok=True)
        for k in secili:
            with open(bekleyen / f"{k}.csv", "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(r for r in yeni if r[1] == k)
        print(f"bitti: {len(yeni)} görüntü; satırlar kayit_bekleyen/ altında (kayit_birlestir.py ile eklenecek)")
        return
    # aynı kaynakların eski satırları (önceki, ada göre yapılmış hatalı eşleştirme) yenileriyle değiştirilir
    kayit = HAVUZ / "kayit.csv"
    with open(kayit, encoding="utf-8", newline="") as f:
        eski = list(csv.reader(f))
    kaynaklar = {s[3] for s in SETLER}
    korunan = [eski[0]] + [r for r in eski[1:] if r[1] not in kaynaklar]
    with open(kayit, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(korunan + yeni)
    print(f"bitti: {len(yeni)} Roboflow görüntüsü havuzda (etiketsiz; kutular oneriler_tohum'da)")


if __name__ == "__main__":
    main()
