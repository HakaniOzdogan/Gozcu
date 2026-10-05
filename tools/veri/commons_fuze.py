"""
Wikimedia Commons'tan füze fotoğrafı toplar (yalnızca serbest lisans).

    python commons_fuze.py tara      # kategori ağacını gezer → commons/aday.json
    python commons_fuze.py indir     # lisans + küçük resim bilgisi alır, indirir → havuza 'etiketsiz' aday ekler

Wikimedia API kuralları: tek bağlantı, istekler arası bekleme, 429'da geri çekilme, tanımlayıcı User-Agent.
"""
import csv
import io
import json
import os
import sys
import time
import urllib.parse
import socket
import urllib.request
from collections import deque
from pathlib import Path

_getaddrinfo = socket.getaddrinfo                       # IPv6 bağlantısı ~170 sn takılıyor (05/10): yalnızca IPv4
socket.getaddrinfo = lambda h, p, f=0, *a, **k: _getaddrinfo(h, p, socket.AF_INET, *a, **k)

from PIL import Image

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
HAVUZ = PROJE / "data" / "havuz"
ISCI = Path(r"C:\Users\Hakan\gozcu_indirme\commons")
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia bot kuralı: User-Agent iletişim bilgisi içermeli; yoksa en sıkı hız sınırına düşülür (kullanıcı izniyle)
UA = "GozcuDatasetBuilder/0.1 (personal research project; low request rate; contact: " + os.environ.get("WIKIMEDIA_ILETISIM", "<e-posta>") + ")"
KOKLER = ["Missile launches", "Ballistic missiles", "Cruise missiles", "Surface-to-air missiles",
          "Air-to-air missiles", "Anti-ship missiles", "Air-to-surface missiles"]
DERINLIK = 3
EN_FAZLA = 8000
UZUN_KENAR = 1280
SERBEST = ("public domain", "pd", "cc0", "cc by", "cc-by")       # CC BY-SA da "cc by" ile eşleşir
BEKLEME = 1.0
GORSEL_BEKLEME = 1.0                                            # görseller arası (hız sınırına takılmamak için)


def iste(params: dict) -> dict:
    params = {**params, "format": "json", "maxlag": "5"}
    url = API + "?" + urllib.parse.urlencode(params)
    for deneme in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                veri = json.loads(r.read())
            time.sleep(BEKLEME)
            if "error" in veri and veri["error"].get("code") == "maxlag":
                time.sleep(10)
                continue
            return veri
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(30 * (deneme + 1))
                continue
            raise
        except Exception:
            time.sleep(10)
    raise RuntimeError(f"istek başarısız: {params}")


def gorsel_indir(url: str) -> bytes:
    """upload.wikimedia.org hız sınırı: 429 gelirse Retry-After kadar (en fazla 10 dk) bekleyip yeniden dener.
    (İlk sürüm 429'u hata sayıp dosyayı atlıyordu: ilk 100 dosyanın 30'u bu yüzden kayboldu.)"""
    for deneme in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            bekle = min(600, int(e.headers.get("retry-after") or 60))
            print(f"  hız sınırı (429): {bekle} sn bekleniyor", flush=True)
            time.sleep(bekle)
    raise RuntimeError("429 sürüyor")


def _durum_kaydet(gorulen_kat, dosyalar, kuyruk):
    """Her kategoriden sonra durumu diske yazar; işlem yarıda kesilirse kaldığı yerden devam edilir."""
    gecici = ISCI / "tara_durum.json.tmp"
    gecici.write_text(json.dumps({"gorulen": sorted(gorulen_kat), "dosyalar": dosyalar,
                                  "kuyruk": list(kuyruk)}, ensure_ascii=False), encoding="utf-8")
    gecici.replace(ISCI / "tara_durum.json")                # yarım yazılmış dosya kalmasın


def tara():
    ISCI.mkdir(parents=True, exist_ok=True)
    durum = ISCI / "tara_durum.json"
    if durum.exists():
        d = json.loads(durum.read_text(encoding="utf-8"))
        gorulen_kat, dosyalar = set(d["gorulen"]), d["dosyalar"]
        kuyruk = deque(tuple(x) for x in d["kuyruk"])
        print(f"kaldığı yerden devam: {len(gorulen_kat)} kategori, {len(dosyalar)} dosya", flush=True)
    else:
        gorulen_kat, dosyalar = set(), {}
        kuyruk = deque((f"Category:{k}", 0) for k in KOKLER)
    while kuyruk and len(dosyalar) < EN_FAZLA:
        kat, d = kuyruk.popleft()
        if kat in gorulen_kat:
            continue
        gorulen_kat.add(kat)
        devam = {}
        while True:
            v = iste({"action": "query", "list": "categorymembers", "cmtitle": kat, "cmlimit": "500",
                      "cmtype": "file|subcat", **devam})
            for m in v["query"]["categorymembers"]:
                t = m["title"]
                if t.startswith("Category:") and d < DERINLIK:
                    kuyruk.append((t, d + 1))
                elif t.startswith("File:") and t.lower().endswith((".jpg", ".jpeg", ".png")):
                    dosyalar.setdefault(t, kat)
            if "continue" not in v:
                break
            devam = v["continue"]
        _durum_kaydet(gorulen_kat, dosyalar, kuyruk)
        print(f"  kategori {len(gorulen_kat)} | dosya {len(dosyalar)} | kuyruk {len(kuyruk)} | {kat[:60]}", flush=True)
    (ISCI / "aday.json").write_text(json.dumps(dosyalar, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"tarama bitti: {len(gorulen_kat)} kategori, {len(dosyalar)} dosya")


def indir():
    dosyalar = json.loads((ISCI / "aday.json").read_text(encoding="utf-8"))
    basliklar = list(dosyalar)
    kayit_satirlari, lisanssiz, hata = [], 0, 0
    for i in range(0, len(basliklar), 50):
        parca = basliklar[i:i + 50]
        try:
            v = iste({"action": "query", "prop": "imageinfo", "titles": "|".join(parca),
                      "iiprop": "url|extmetadata|size", "iiurlwidth": str(UZUN_KENAR)})
        except RuntimeError:          # tek bir 50'lik grup bütün çalışmayı (ve kayıtları) düşürmesin
            print(f"  UYARI: {i}-{i + 50} arası bilgi alınamadı, atlandı (yeniden çalıştırınca denenir)", flush=True)
            hata += len(parca)
            continue
        for s in v["query"]["pages"].values():
            if "imageinfo" not in s:
                continue
            ii = s["imageinfo"][0]
            lisans = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")
            if not any(l in lisans.lower() for l in SERBEST) or "nc" in lisans.lower().split("-"):
                lisanssiz += 1
                continue
            if min(ii.get("width", 0), ii.get("height", 0)) < 300:
                continue
            ad = "commons__" + str(s["pageid"])
            yazar = ii.get("extmetadata", {}).get("Artist", {}).get("value", "")[:120]
            if (HAVUZ / "images" / f"{ad}.jpg").exists():      # önceki (yarıda kalmış) çalıştırmada inmiş: yalnızca kaydet
                kayit_satirlari.append([f"{ad}.jpg", "commons", f"{lisans} | {s['title']} | {yazar}", "", "etiketsiz"])
                continue
            try:
                img = Image.open(io.BytesIO(gorsel_indir(ii.get("thumburl") or ii["url"])))
                img.load()
                time.sleep(GORSEL_BEKLEME)
                img = img.convert("RGB")
                w, h = img.size
                o = min(1.0, UZUN_KENAR / max(w, h))
                if o < 1:
                    img = img.resize((round(w * o), round(h * o)), Image.LANCZOS)
                img.save(HAVUZ / "images" / f"{ad}.jpg", quality=90)
                kayit_satirlari.append([f"{ad}.jpg", "commons", f"{lisans} | {s['title']} | {yazar}", "", "etiketsiz"])
            except Exception:
                hata += 1
        print(f"  {min(i + 50, len(basliklar))}/{len(basliklar)} | indirilen {len(kayit_satirlari)} | "
              f"lisans dışı {lisanssiz} | hata {hata}", flush=True)
    kayit = HAVUZ / "kayit.csv"
    with open(kayit, encoding="utf-8", newline="") as f:
        eski = [r for r in csv.reader(f)]
    # Önceki çalıştırmaların satırları korunur; aynı dosya adı ikinci kez eklenmez
    baslik, eski = eski[0], eski[1:]
    var = {r[0] for r in eski}
    kayit_satirlari = [r for r in kayit_satirlari if r[0] not in var]
    with open(kayit, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(baslik)
        w.writerows(eski + kayit_satirlari)
    print(f"indirme bitti: {len(kayit_satirlari)} görüntü havuza eklendi (etiketsiz)")


if __name__ == "__main__":
    {"tara": tara, "indir": indir}[sys.argv[1]]()
