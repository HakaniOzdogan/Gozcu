"""
Havuzdan son eğitim veri setini seçer.

Adımlar:
 1. Uygunluk: gözle denetimden geçmeyen / güvenilmez görüntüler dışlanır.
 2. Video grubu sınırı: aynı videodan en fazla VIDEO_SINIRI kare (zamana yayılmış).
 3. Yakın kopya: pHash VE dHash mesafesi <= ESIK olan görüntüler aynı kümede; kümeden tek temsilci.
    90/180/270° döndürülmüş ya da aynalanmış kopyalar da yakalanır (hash.npz'deki varyant izleri).
 4. Denge: her sınıf için en fazla HEDEF görüntü; az olan sınıftan başlanır.
 5. Bölme: train/val/test kümeye (ve video grubuna) göre — kopyası farklı bölüme düşemez.

    python secim.py [--hedef 2000] [--esik 12]
"""
import argparse
import csv
import hashlib
import json
import random
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
HAVUZ = PROJE / "data" / "havuz"
CIKIS = PROJE / "data" / "gozcu_v1"
# Havuz etiketleri 5 sınıflı kalır; eğitim seti 4 sınıflı yazılır.
# Karar (2026-10-04, kullanıcı): "diger_ucak" kaldırıldı, bu uçaklar (yolcu, nakliye, bombardıman, tanker...)
# tek uçak sınıfına katıldı — model savaş uçağı/diğer uçak sınırıyla uğraşmasın (v1'de en büyük karışıklık %20-22).
# Sınıf adı da kullanıcı kararıyla "ucak" (savaş + diğer bütün sabit kanatlı/insanlı uçaklar).
HAVUZ_SINIFLAR = ["savas_ucagi", "helikopter", "iha", "fuze", "diger_ucak"]
BIRLESTIR = {"savas_ucagi": "ucak", "diger_ucak": "ucak"}
SINIFLAR = list(dict.fromkeys(BIRLESTIR.get(c, c) for c in HAVUZ_SINIFLAR))       # ucak, helikopter, iha, fuze
SINIF_ID = {i: SINIFLAR.index(BIRLESTIR.get(c, c)) for i, c in enumerate(HAVUZ_SINIFLAR)}   # havuz id → çıkış id


def sinif_listesi(metin: str) -> list[str]:
    """kayit.csv 'siniflar' alanı → çıkış sınıfları (birleştirilmiş, tekrarsız, sıralı)."""
    return sorted({BIRLESTIR.get(c, c) for c in metin.split("|") if c}, key=SINIFLAR.index)
VIDEO_SINIRI = 3
# Aynı nesne birden çok kaynakta varsa tercih sırası (güvenilir etiket önce)
KAYNAK_ONCELIK = {"openimages": 0, "kaggle_askeri": 1, "commons": 2, "imagenet_missile": 3, "seraphim": 4,
                  "airdefense": 5, "drone_sshikamaru": 6}


def sayilar(dosya: Path) -> set[int]:
    return {int(x) for x in dosya.read_text().split()} if dosya.exists() else set()


def airdefense_kabul() -> set[str]:
    """Air Defense: yalnızca gerçek fotoğraflar (imgi_*) ve gözle denetimden geçenler."""
    d = HAVUZ / "denetim"
    liste1 = {int(r["no"]): r["dosya"] for r in csv.DictReader(open(d / "ad_imgi" / "liste.csv", encoding="utf-8"))}
    red1 = sayilar(d / "ad_imgi" / "red.txt")
    kabul = {f for n, f in liste1.items() if n < 384 and n not in red1}        # ilk 8 sayfa: tüm sınıflar
    liste2 = {int(r["no"]): r["dosya"] for r in csv.DictReader(open(d / "ad_fuze" / "liste.csv", encoding="utf-8"))}
    kabul |= {liste2[n] for n in sayilar(d / "ad_fuze" / "kabul.txt")}         # 384+: yalnızca füzeler
    return kabul


def oi_fuze_kabul() -> set[str]:
    """Open Images 'Missile' sınıfının ~%95'i hobi/uzay roketi çıktı; yalnızca gözle onaylananlar."""
    d = HAVUZ / "denetim" / "oi_fuze"
    liste = {int(r["no"]): r["dosya"] for r in csv.DictReader(open(d / "liste.csv", encoding="utf-8"))}
    return {liste[n] for n in sayilar(d / "kabul.txt")}


def uygun_mu(r: dict, ad_kabul: set[str], oi_kabul: set[str]) -> bool:
    k, n = r["kaynak"], r["not"]
    if k == "airdefense":
        return r["dosya"] in ad_kabul
    if k in ("imagenet_missile", "commons"):
        return n == "dogrulandi"                 # yalnızca gözle doğrulanmış otomatik kutular
    if k == "openimages":
        if n == "rocket":                        # uzay/hobi roketleri
            return False
        if "fuze" in r["siniflar"]:
            return r["dosya"] in oi_kabul
        return True                              # Helicopter
    return True


def video_grubu(dosya: str) -> str | None:
    m = re.match(r"drone__(video\d+)_\d+\.jpg$", dosya)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hedef", type=int, default=None,
                    help="sınıf başına üst sınır. Verilmezse: eşit modda SINIR YOK, diğer modda 2000")
    ap.add_argument("--esit", action="store_true",
                    help="bütün sınıfları en az benzersiz görüntüsü olan sınıfın sayısına eşitle "
                         "(N = o sınıfın tamamı; --hedef yalnızca açıkça verilirse sınırlar)")
    ap.add_argument("--cikis", default=None, help="çıkış klasörü (varsayılan data/gozcu_v1)")
    ap.add_argument("--esik", type=int, default=12)
    ap.add_argument("--tohum", type=int, default=42)
    ap.add_argument("--esit_kutu", action="store_true",
                    help="--esit ile: görüntü yerine KUTU sayısını eşitle (kullanıcı kararı 05/10: YOLO sınıf kaybı "
                         "kutu başına; N = en az kutusu olan sınıfın bütün kutuları)")
    ap.add_argument("--artan_test", action="store_true",
                    help="eşit seçime girmeyen benzersiz görüntüleri yalnızca ek test seti (images/test_ek) yap "
                         "(kullanıcı kararı 05/10: eğitim/doğrulama/ana test dengeli, fazlalar sadece testte)")
    a = ap.parse_args()
    rng = random.Random(a.tohum)
    global CIKIS
    if a.cikis:
        CIKIS = PROJE / a.cikis

    kayit = list(csv.DictReader(open(HAVUZ / "kayit.csv", encoding="utf-8")))
    ad_kabul, oi_kabul = airdefense_kabul(), oi_fuze_kabul()
    aday = {r["dosya"]: {**r, "siniflar": "|".join(sinif_listesi(r["siniflar"]))}
            for r in kayit if uygun_mu(r, ad_kabul, oi_kabul) and r["siniflar"]}
    print(f"1) uygun aday: {len(aday)}  " + str(Counter(r["kaynak"] for r in aday.values())))

    # 2) video grubu sınırı: her videodan zamana yayılmış en fazla VIDEO_SINIRI kare
    gruplar = defaultdict(list)
    for f in aday:
        g = video_grubu(f)
        if g:
            gruplar[g].append(f)
    for g, fs in gruplar.items():
        fs.sort(key=lambda x: int(re.search(r"_(\d+)\.jpg$", x).group(1)))
        if len(fs) > VIDEO_SINIRI:
            tut = {fs[round(i * (len(fs) - 1) / (VIDEO_SINIRI - 1))] for i in range(VIDEO_SINIRI)}
            for f in fs:
                if f not in tut:
                    del aday[f]
    print(f"2) video sınırı sonrası: {len(aday)}")

    # 3) yakın kopya kümeleme (yalnızca adaylar arasında)
    z = np.load(HAVUZ / "hash.npz")
    idx = {n: i for i, n in enumerate(z["adlar"])}
    eksik = [f for f in aday if f not in idx]
    if eksik:
        raise SystemExit(f"HATA: {len(eksik)} adayın parmak izi yok (ör. {eksik[:3]}). "
                         "Önce 'python yakin_kopya.py hash' çalıştırın; aksi hâlde bu görüntüler sessizce düşerdi.")
    adlar = list(aday)
    sec = [idx[f] for f in adlar]
    p, d = z["p"][sec], z["d"][sec]
    # döndürülmüş/aynalanmış kopyalar: i'nin varyantı j'nin orijinaline yakınsa da kopya (90/180/270 + ayna)
    pv, dv = (z["pv"][sec], z["dv"][sec]) if "pv" in z.files else (None, None)
    ebeveyn = list(range(len(adlar)))

    def bul(x):
        while ebeveyn[x] != x:
            ebeveyn[x] = ebeveyn[ebeveyn[x]]
            x = ebeveyn[x]
        return x

    cift = 0
    for i in range(len(adlar) - 1):
        yakin = (np.bitwise_count(p[i] ^ p[i + 1:]) <= a.esik) & (np.bitwise_count(d[i] ^ d[i + 1:]) <= a.esik)
        if pv is not None:
            for v in range(pv.shape[1]):
                yakin |= (np.bitwise_count(pv[i, v] ^ p[i + 1:]) <= a.esik) &                          (np.bitwise_count(dv[i, v] ^ d[i + 1:]) <= a.esik)
        js = np.nonzero(yakin)[0]
        for j in js:
            ebeveyn[bul(i)] = bul(i + 1 + j)
            cift += 1
    import rf_orijinal                               # Roboflow augment kardeşleri (keyfi açılı döndürme) tek küme
    sira = {f: i for i, f in enumerate(adlar)}
    for g in rf_orijinal.kardes_gruplari():
        g = [sira[f] for f in g if f in sira]
        for i in g[1:]:
            ebeveyn[bul(i)] = bul(g[0])
    kumeler = defaultdict(list)
    for i, f in enumerate(adlar):
        kumeler[bul(i)].append(f)
    temsilci = {}
    for k, fs in kumeler.items():
        fs.sort(key=lambda f: (KAYNAK_ONCELIK.get(aday[f]["kaynak"], 9), f))
        temsilci[fs[0]] = k
    print(f"3) yakın kopya: {cift} çift, {len(adlar)} → {len(temsilci)} benzersiz")

    # 4) dengeli seçim: az olandan başla; bir görüntü birden çok sınıfı sayabilir
    sinif_gorsel = defaultdict(list)
    for f in temsilci:
        for s in aday[f]["siniflar"].split("|"):
            sinif_gorsel[s].append(f)
    if a.esit_kutu:                          # görüntü başına sınıf ağırlığı = o sınıfın kutu sayısı
        agirlik = {}
        for f in temsilci:
            c = Counter(SINIFLAR[SINIF_ID[int(l.split()[0])]]
                        for l in (HAVUZ / "labels" / f"{Path(f).stem}.txt").read_text().splitlines() if l.strip())
            agirlik[f] = c
    else:
        agirlik = {f: Counter(aday[f]["siniflar"].split("|")) for f in temsilci}
    mevcut = {s: sum(agirlik[f][s] for f in sinif_gorsel[s]) for s in SINIFLAR}
    if a.esit:
        # N = en az veriye sahip sınıfın TAMAMI; üst sınır yalnızca kullanıcı açıkça verdiyse
        hedef = min(mevcut.values()) if a.hedef is None else min(a.hedef, min(mevcut.values()))
    else:
        hedef = a.hedef or 2000
    print(f"4) sınıf başına benzersiz aday: {mevcut} → hedef {hedef}" + (" (eşit N)" if a.esit else ""))
    secilen, sayac = set(), Counter()
    for s in sorted(SINIFLAR, key=lambda s: len(sinif_gorsel[s])):
        havuz = [f for f in sinif_gorsel[s] if f not in secilen]
        rng.shuffle(havuz)
        for f in havuz:
            if sayac[s] >= hedef:
                break
            if a.esit and any(sayac[t] + n > hedef for t, n in agirlik[f].items()):
                continue                         # bir sınıfı hedefin üstüne taşırdı → eşitliği bozar
            secilen.add(f)
            for t, n in agirlik[f].items():
                sayac[t] += n
    print(f"4) seçilen: {len(secilen)} görüntü | sınıf başına {'kutu' if a.esit_kutu else 'görüntü'}: {dict(sayac)} | "
          f"görüntü: { {t: len([f for f in secilen if t in agirlik[f]]) for t in SINIFLAR} }")

    # 5) bölme: küme kimliğine göre deterministik
    if CIKIS.exists():
        shutil.rmtree(CIKIS)
    artan = sorted(set(temsilci) - secilen) if a.artan_test else []
    for b in ("train", "val", "test") + (("test_ek",) if artan else ()):
        (CIKIS / "images" / b).mkdir(parents=True)
        (CIKIS / "labels" / b).mkdir(parents=True)
    kutu, bolum_sinif, manifest = Counter(), defaultdict(Counter), []
    for f in sorted(secilen) + artan:
        if f in secilen:
            anahtar = video_grubu(f) or str(temsilci[f])
            h = int(hashlib.md5(anahtar.encode()).hexdigest(), 16) % 100
            b = "train" if h < 80 else "val" if h < 90 else "test"
        else:
            b = "test_ek"                    # ayrı küme temsilcisi: eğitimdeki hiçbir görüntünün yakın kopyası değil
        stem = Path(f).stem
        shutil.copy(HAVUZ / "images" / f, CIKIS / "images" / b / f)
        satirlar = []
        for l in (HAVUZ / "labels" / f"{stem}.txt").read_text().splitlines():
            if l.strip():
                c, *xywh = l.split()
                yeni = SINIF_ID[int(c)]
                satirlar.append(" ".join([str(yeni), *xywh]))
                kutu[b, SINIFLAR[yeni]] += 1
        (CIKIS / "labels" / b / f"{stem}.txt").write_text("\n".join(satirlar))
        for s in aday[f]["siniflar"].split("|"):
            bolum_sinif[b][s] += 1
        manifest.append({"dosya": f, "bolum": b, "kaynak": aday[f]["kaynak"], "lisans": aday[f]["lisans"],
                         "siniflar": aday[f]["siniflar"]})
    (CIKIS / "data.yaml").write_text(
        f"path: {CIKIS.as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"
        + "".join(f"  {i}: {s}\n" for i, s in enumerate(SINIFLAR)), encoding="utf-8")
    with open(CIKIS / "manifest.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=manifest[0].keys())
        w.writeheader()
        w.writerows(manifest)
    ozet = {"hedef": hedef, "esit": a.esit, "esik": a.esik, "goruntu": len(secilen), "sinif_goruntu": dict(sayac),
            "sinif_kutu": {b: {s: kutu[b, s] for s in SINIFLAR} for b in bolum_sinif}, "bolum": {b: dict(c) for b, c in bolum_sinif.items()},
            "kaynak": dict(Counter(m["kaynak"] for m in manifest))}
    (CIKIS / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    print("5) " + json.dumps(ozet, ensure_ascii=False))


if __name__ == "__main__":
    main()
