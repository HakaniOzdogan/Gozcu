"""
DVIDS'ten (ABD ordusu görsel arşivi, kamu malı) füze fotoğrafı toplar.

    python dvids_fuze.py tara      # arama sorgularını sayfa sayfa gezer → dvids/aday.json
    python dvids_fuze.py indir     # etkinlik başına en fazla ETKINLIK_SINIRI kare indirir → havuza 'etiketsiz' aday

API anahtarı: C:\\Users\\Hakan\\.dvids\\api_key.txt (yalnızca public key; ekrana/loga yazılmaz).
Aynı etkinliğin (aynı başlık) onlarca karesi art arda gelir; "her görüntü farklı" kuralı için etkinlik başına
sınır uygulanır, ardından havuzun yakın-kopya ayıklaması da çalışır.
"""
import csv
import io
import json
import re
import sys
import time
import urllib.parse
import socket
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_getaddrinfo = socket.getaddrinfo                       # IPv6 bağlantısı ~170 sn takılıyor (05/10): yalnızca IPv4
socket.getaddrinfo = lambda h, p, f=0, *a, **k: _getaddrinfo(h, p, socket.AF_INET, *a, **k)

from PIL import Image

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
HAVUZ = PROJE / "data" / "havuz"
ISCI = Path(r"C:\Users\Hakan\gozcu_indirme\dvids")
API = "https://api.dvidshub.net/search"
ANAHTAR = (Path.home() / ".dvids" / "api_key.txt").read_text().strip()
UA = "GozcuDatasetBuilder/0.1 (personal research project; low request rate)"
SORGULAR = [
    "missile launch", "missile test", "missile fired", "missile live-fire", "surface-to-air missile",
    "Patriot missile", "NASAMS", "THAAD", "HIMARS", "GMLRS", "ATACMS", "Precision Strike Missile", "MLRS rocket",
    "Javelin missile", "TOW missile", "Stinger missile", "Avenger air defense", "Hellfire missile",
    "Standard Missile", "SM-2 missile", "SM-3 missile", "SM-6 missile", "Tomahawk missile", "Harpoon missile",
    "Evolved Sea Sparrow Missile", "Rolling Airframe Missile", "Naval Strike Missile",
    "Minuteman III launch", "Trident missile launch", "AIM-9 Sidewinder", "AIM-120 AMRAAM", "AGM-88 HARM",
    "JASSM", "Maverick missile", "anti-ship missile", "cruise missile", "ballistic missile",
    # 2. tur (kaynak araştırması, 2026-10-04): füzenin görünür olduğu yeni sorgular
    "interceptor launch", "surface-to-air missile", "rocket artillery live fire", "Rolling Airframe Missile",
    "Sea Sparrow", "Aegis Ashore missile", "Arrow 3", "Minuteman III test launch", "Trident II D5",
    "Sentinel ICBM", "AGM-114 Hellfire fired", "Hydra rocket", "AMRAAM", "AIM-7 Sparrow", "Chaparral",
    "Excalibur", "Stryker Javelin", "missile reload", "Aegis missile launch", "Mk 41 vertical launching",
    "Iron Dome", "Spike missile", "Brimstone", "Typhon", "Dark Eagle hypersonic", "MSHORAD", "IFPC",
    "Kwajalein missile", "Pacific Missile Range", "Vandenberg launch",
]
SAYFA_BOYU = 50
EN_FAZLA_SAYFA = 20            # API arama başına 1000 sonuçla sınırlı
ETKINLIK_SINIRI = 3
GENISLIK = "1000w_q95"         # DVIDS küçük resim boyutu (uzun kenar ~1000 px)
BEKLEME = 1.0
PARALEL = 4                                   # IPv4 düzeltmesinden sonra (05/10) indirme hafif


def iste(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode({"api_key": ANAHTAR, **params})
    for deneme in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                veri = json.loads(r.read())
            time.sleep(BEKLEME)
            return veri
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(30 * (deneme + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}") from None          # URL'yi (anahtarı) hataya yazma
        except Exception:
            time.sleep(10)
    raise RuntimeError("istek başarısız")


def etkinlik(baslik: str) -> str:
    """Aynı etkinliğin kareleri aynı/benzer başlık taşır: rakamları ve noktalamayı at, küçült."""
    return re.sub(r"[^a-z ]", "", baslik.lower()).strip()


def tara():
    ISCI.mkdir(parents=True, exist_ok=True)
    aday_yolu = ISCI / "aday.json"
    adaylar = json.loads(aday_yolu.read_text(encoding="utf-8")) if aday_yolu.exists() else {}
    bitenler = set(adaylar.pop("_biten_sorgular", []))
    for q in SORGULAR:
        if q in bitenler:
            continue
        yeni = 0
        for sayfa in range(1, EN_FAZLA_SAYFA + 1):
            v = iste({"q": q, "type": "image", "max_results": SAYFA_BOYU, "page": sayfa})
            sonuc = v.get("results", [])
            for r in sonuc:
                if r["id"] not in adaylar and r.get("thumbnail"):
                    adaylar[r["id"]] = {"baslik": r.get("title", ""), "kucuk": r["thumbnail"],
                                        "birim": r.get("unit_name", ""), "tarih": r.get("date", "")[:10],
                                        "sorgu": q, "w": r.get("width", 0), "h": r.get("height", 0)}
                    yeni += 1
            if len(sonuc) < SAYFA_BOYU:
                break
        bitenler.add(q)
        aday_yolu.write_text(json.dumps({**adaylar, "_biten_sorgular": sorted(bitenler)}, ensure_ascii=False),
                             encoding="utf-8")
        print(f"  {q!r}: +{yeni} | toplam {len(adaylar)} | etkinlik {len({etkinlik(a['baslik']) for a in adaylar.values()})}",
              flush=True)
    print(f"tarama bitti: {len(adaylar)} görsel")


def indir():
    adaylar = json.loads((ISCI / "aday.json").read_text(encoding="utf-8"))
    adaylar.pop("_biten_sorgular", None)
    gruplar = defaultdict(list)
    for i, a in adaylar.items():
        if min(a["w"], a["h"]) >= 400:
            gruplar[(etkinlik(a["baslik"]), a["tarih"])].append(i)
    secim = []
    for ids in gruplar.values():
        ids.sort()
        n = len(ids)
        secim += [ids[round(k * (n - 1) / max(1, ETKINLIK_SINIRI - 1))] for k in range(min(n, ETKINLIK_SINIRI))]
    secim = sorted(set(secim))
    print(f"{len(adaylar)} aday → {len(gruplar)} etkinlik → {len(secim)} görsel indirilecek", flush=True)
    def indir_bir(i):
        ad = f"dvids__{i.split(':')[1]}.jpg"
        if not (HAVUZ / "images" / ad).exists():
            url = re.sub(r"/[^/]+\.jpg$", f"/{GENISLIK}.jpg", adaylar[i]["kucuk"])
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                    img = Image.open(io.BytesIO(r.read()))
                    img.load()
                img.convert("RGB").save(HAVUZ / "images" / ad, quality=92)
                time.sleep(0.3)
            except Exception:
                return None
        a = adaylar[i]
        return [ad, "dvids", f"public domain (DVIDS) | {a['baslik'][:100]} | {a['birim'][:60]}", "", "etiketsiz"]

    yeni, hata = [], 0
    with ThreadPoolExecutor(PARALEL) as ex:                   # CDN'e nazik: az sayıda eşzamanlı bağlantı
        for k, r in enumerate(ex.map(indir_bir, secim), 1):
            if r is None:
                hata += 1
            else:
                yeni.append(r)
            if k % 500 == 0:
                print(f"  {k}/{len(secim)} | hata {hata}", flush=True)
    kayit = HAVUZ / "kayit.csv"
    with open(kayit, encoding="utf-8", newline="") as f:
        satirlar = list(csv.reader(f))
    var = {r[0] for r in satirlar[1:]}
    ekle = [r for r in yeni if r[0] not in var]
    with open(kayit, "a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(ekle)
    print(f"indirme bitti: {len(ekle)} yeni görüntü havuza eklendi (etiketsiz), hata {hata}")


if __name__ == "__main__":
    {"tara": tara, "indir": indir}[sys.argv[1]]()
