"""
v2 aday denetimi: yalnızca BENZERSİZ adaylar (kumeler_v2.csv'de temsilci_aday=1) numaralı sayfalarda gösterilir.

    python denetim_v2.py durum                    # kaç sayfa, kaçı kararlı
    python denetim_v2.py sayfa <n>                # data/havuz/denetim/v2/sayfa_<n>.jpg (24 görüntü, öneriler çizili)
    python denetim_v2.py karar <n> [red no ...] [S<no> T<no> Y<no>]
                                                  # sayfadaki diğer bütün görüntüler KABUL, sayılar RED;
                                                  # S/T/Y: görüntü yan/ters dönmüş ama kutular doğru → döndürülerek
                                                  # KABUL (S=saat yönünde 90°, T=saatin tersine 90°, Y=180°)
                                                  # K<no>: KENARA (emin değilim, < %80): eğitime girmez,
                                                  # füze dışı sınıflarda yerine yeni görüntü bulunur; füzede en sonda
                                                  # büyütülerek yeniden incelenir, yalnızca emin olunanlar alınır
    python denetim_v2.py uygula                   # kabulleri havuza etiket olarak yazar, kayit.csv'yi günceller

Kabul ölçütü: görüntüdeki bütün hedefler kutulu ve her kutu doğru sınıfta. Eksik kutu, yanlış sınıf, hedef
olmayan şeye kutu, çizim/infografik/oyun görüntüsü → RED. (v1 dersi: etiketi eksik nesne = yanlış alarm.)
"""
import csv
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HAVUZ = Path(__file__).resolve().parents[2] / "data" / "havuz"
KLASOR = HAVUZ / "denetim" / "v2"
# Birden çok denetim agent'ı aynı anda çalışabilir: her biri yalnızca KENDİ dosyasına yazar
# (DENETIM_AJAN=1 → kararlar_1.csv); okuma bütün kararlar*.csv dosyalarını birleştirir.
AJAN = os.environ.get("DENETIM_AJAN", "")
KARAR = KLASOR / (f"kararlar_{AJAN}.csv" if AJAN else "kararlar.csv")
TUR = os.environ.get("DENETIM_TUR", "")          # yeni aday turları ayrı listede (1. tur numaraları kaymasın)
EK = f"_{TUR}" if TUR else ""
LISTE = KLASOR / f"sayfa_listesi{EK}.txt"    # sabit sayfa sırası: sonradan eklenen adaylar sayfa numaralarını kaydırmasın
ONERI_KLASORLERI = ["oneriler5"]           # Grounding DINO (+ hazır setlerin insan kutuları), bkz. oneri_gdino.py
HAVUZ_SINIFLAR = ["savas_ucagi", "helikopter", "iha", "fuze", "diger_ucak"]
ETIKET = {0: "ucak", 1: "heli", 2: "iha", 3: "fuze", 4: "ucak"}          # v2 sınıf adlarıyla göster
RENK = {0: "#2a78d6", 1: "#eb6834", 2: "#1baf7a", 3: "#e8102e", 4: "#2a78d6"}
SAYFA = 24
KOL, W, H = 6, 330, 250
if os.environ.get("DENETIM_BUYUK"):              # kenara son incelemesi: büyük kareler (16'lık, 480x380)
    SAYFA, KOL, W, H = 16, 4, 480, 380


def adaylar() -> list[str]:
    """Benzersiz adaylardan önerisi olanlar (önerisi olmayan görüntüde denetlenecek bir şey yok).
    İlk çağrıda sayfa_listesi.txt'ye dondurulur; sonraki bütün çağrılar (bütün agent'lar) aynı sırayı görür."""
    if LISTE.exists():
        return LISTE.read_text(encoding="utf-8").split()
    karar_verilmis = kararlar()                   # önceki turlarda karar verilenler yeniden sorulmaz
    with open(HAVUZ / "kumeler_v2.csv", encoding="utf-8") as f:
        liste = sorted(r["dosya"] for r in csv.DictReader(f)
                       if r["temsilci_aday"] == "1" and r["dosya"] not in karar_verilmis
                       and oneri_yolu(r["dosya"]) is not None)
    KLASOR.mkdir(parents=True, exist_ok=True)
    LISTE.write_text("\n".join(liste), encoding="utf-8")
    return liste


def oneri_yolu(dosya: str) -> Path | None:
    for k in ONERI_KLASORLERI:
        p = HAVUZ / k / f"{Path(dosya).stem}.txt"
        if p.exists():
            return p
    return None


def kararlar(yalniz_kendi: bool = False) -> dict[str, str]:
    out = {}
    for yol in ([KARAR] if yalniz_kendi else sorted(KLASOR.glob("kararlar*.csv"))):
        if yol.exists():
            with open(yol, encoding="utf-8") as f:
                out.update({r["dosya"]: r["karar"] for r in csv.DictReader(f)})
    return out


def font(boy):
    try:
        return ImageFont.truetype("arialbd.ttf", boy)
    except OSError:
        return ImageFont.load_default()


def _ciz(liste: list[str], satirlar, kol: int, tw: int, th: int, cikis: Path):
    """Küçük resim sayfası: satirlar(dosya) → o görüntüde çizilecek YOLO satırları."""
    KLASOR.mkdir(parents=True, exist_ok=True)
    tuval = Image.new("RGB", (kol * tw, ((len(liste) + kol - 1) // kol) * th), "white")
    f_no, f_et = font(22), font(13)
    for k, dosya in enumerate(liste):
        img = Image.open(HAVUZ / "images" / dosya).convert("RGB")
        iw, ih = img.size
        d = ImageDraw.Draw(img)
        kal = max(3, iw // 160)
        kutular = [(int(c), *map(float, xywh)) for c, *xywh in (l.split() for l in satirlar(dosya))]
        for c, x, y, w, h in kutular:
            d.rectangle([(x - w / 2) * iw, (y - h / 2) * ih, (x + w / 2) * iw, (y + h / 2) * ih],
                        outline=RENK[c], width=kal)
        img.thumbnail((tw - 6, th - 24))
        d2 = ImageDraw.Draw(img)
        # sınıf adlarını küçültülmüş görüntüye yaz (okunur kalsın)
        s = img.width / iw
        for i, (c, x, y, w, h) in enumerate(kutular):
            x1, y1 = (x - w / 2) * iw * s, (y - h / 2) * ih * s
            d2.rectangle([x1, max(0, y1 - 15), x1 + 46, max(15, y1)], fill=RENK[c])
            d2.text((x1 + 2, max(0, y1 - 15)), f"{ETIKET[c]}.{i}", fill="white", font=f_et)   # kutu no: düzeltme için
        ox, oy = (k % kol) * tw, (k // kol) * th
        tuval.paste(img, (ox + 3, oy + 22))
        ImageDraw.Draw(tuval).text((ox + 4, oy), f"{k}", fill="black", font=f_no)
        ImageDraw.Draw(tuval).text((ox + 40, oy + 4), dosya.split("__")[0], fill="#666", font=f_et)
    tuval.save(cikis, quality=88)
    print(cikis)


def sayfa(n: int):
    _ciz(adaylar()[n * SAYFA:(n + 1) * SAYFA],
         lambda f: [l for l in oneri_yolu(f).read_text().splitlines() if l.strip()],
         KOL, W, H, KLASOR / f"sayfa{EK}_{n:04d}.jpg")


# --- İkinci göz: kabul edilenlerin bağımsız doğrulaması (düzeltmeler uygulanmış, büyük kareler) ---
DLISTE = KLASOR / f"dogrulama_listesi{EK}.txt"
DSAYFA, DKOL, DW, DH = 16, 4, 480, 380


def dogrulama_listesi() -> list[str]:
    if DLISTE.exists():
        return DLISTE.read_text(encoding="utf-8").split()
    k = kararlar()
    liste = [f for f in adaylar() if k.get(f, "").startswith("kabul")]
    DLISTE.write_text("\n".join(liste), encoding="utf-8")
    return liste


def dsayfa(n: int):
    k = kararlar()
    _ciz(dogrulama_listesi()[n * DSAYFA:(n + 1) * DSAYFA],
         lambda f: duzelt([l for l in oneri_yolu(f).read_text().splitlines() if l.strip()],
                          k[f].partition(";")[2]),
         DKOL, DW, DH, KLASOR / f"dogrula{EK}_{n:04d}.jpg")


def dkarar(n: int, hatali: set[int]):
    """Doğrulamada hatalı bulunanlar KENARA'ya alınır (kararlar_z<ajan>.csv en son okunur, öncekileri ezer)."""
    liste = dogrulama_listesi()[n * DSAYFA:(n + 1) * DSAYFA]
    yol = KLASOR / f"kararlar_z{AJAN}.csv"
    mevcut = {}
    if yol.exists():
        with open(yol, encoding="utf-8") as f:
            mevcut = {r["dosya"]: r["karar"] for r in csv.DictReader(f)}
    for i in hatali:
        mevcut[liste[i]] = "kenara"
    with open(yol, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "karar"])
        w.writerows(sorted(mevcut.items()))
    with open(KLASOR / f"dogrulanan_sayfalar{EK}.txt", "a", encoding="utf-8") as f:
        f.write(f"{n}\n")
    print(f"doğrulama sayfa {n}: {len(liste) - len(hatali)} onay, {len(hatali)} hatalı → kenara")


DONDUR = {"S": Image.Transpose.ROTATE_270, "T": Image.Transpose.ROTATE_90, "Y": Image.Transpose.ROTATE_180}


def kutu_dondur(satir: str, yon: str) -> str:
    c, x, y, w, h = satir.split()
    x, y, w, h = map(float, (x, y, w, h))
    if yon == "S":                        # saat yönünde 90°: (x, y) → (1 - y, x)
        x, y, w, h = 1 - y, x, h, w
    elif yon == "T":                      # saatin tersine 90°: (x, y) → (y, 1 - x)
        x, y, w, h = y, 1 - x, h, w
    else:                                 # 180°
        x, y = 1 - x, 1 - y
    return f"{c} {x:.6f} {y:.6f} {w:.6f} {h:.6f}"


SINIF_KOD = {"ucak": 0, "heli": 1, "iha": 2, "fuze": 3}


def duzelt(satirlar: list[str], duzeltmeler: str) -> list[str]:
    """'0=fuze,2=x' → 0. kutunun sınıfı fuze olur, 2. kutu silinir (kutu no = sayfada 'sinif.no')."""
    satirlar = list(satirlar)
    for parca in filter(None, duzeltmeler.split(",")):
        i, _, yeni = parca.partition("=")
        i = int(i)
        satirlar[i] = None if yeni == "x" else f"{SINIF_KOD[yeni]} {satirlar[i].split(maxsplit=1)[1]}"
    return [l for l in satirlar if l]


def karar(n: int, red: set[int], dondur: dict[int, str], kenara: set[int] = frozenset(),
          duz: dict[int, list[str]] = None):
    liste = adaylar()[n * SAYFA:(n + 1) * SAYFA]
    duz = duz or {}
    for k, ds in duz.items():                     # yanlış kutu no / sınıf adı → hemen hata ver
        duzelt([l for l in oneri_yolu(liste[k]).read_text().splitlines() if l.strip()], ",".join(ds))
    mevcut = kararlar(yalniz_kendi=True)
    for k, dosya in enumerate(liste):
        temel = ("kenara" if k in kenara else "red" if k in red
                 else f"kabul_{dondur[k]}" if k in dondur else "kabul")
        mevcut[dosya] = temel + (f";{','.join(duz[k])}" if temel.startswith("kabul") and k in duz else "")
    with open(KARAR, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "karar"])
        w.writerows(sorted(mevcut.items()))
    print(f"sayfa {n}: kabul {len(liste) - len((red | set(kenara)) & set(range(len(liste))))} "
          f"(döndürülen {len(dondur)}), red {len(red)}, kenara {len(kenara)}")


def durum():
    liste, k = adaylar(), kararlar()
    karar_verilen = [f for f in liste if f in k]
    print(f"benzersiz aday {len(liste)} | sayfa {(len(liste) + SAYFA - 1) // SAYFA} | karar verilen "
          f"{len(karar_verilen)} (kabul {sum(k[f].startswith('kabul') for f in karar_verilen)}, "
          f"red {sum(k[f] == 'red' for f in karar_verilen)}, kenara {sum(k[f] == 'kenara' for f in karar_verilen)}) | "
          f"ilk kararsız sayfa "
          f"{next((i // SAYFA for i, f in enumerate(liste) if f not in k), '-')}")


def uygula():
    k = kararlar()
    tur_listesi = set(adaylar())          # yalnızca bu turun görüntüleri: başka turun 2. gözden geçmemiş kararları uygulanmasın
    k = {f: v for f, v in k.items() if f in tur_listesi}
    with open(HAVUZ / "kayit.csv", encoding="utf-8") as f:
        kayit = list(csv.DictReader(f))
    kabul = red = 0
    for r in kayit:
        if r["dosya"] not in k:
            continue
        if r["not"] == "dogrulandi":      # ikinci uygula: döndürme/düzeltme tekrar edilmesin
            if k[r["dosya"]] == "kenara":  # sonradan yapılan doğrulama hatalı buldu: eğitimden çıkar
                (HAVUZ / "labels" / f"{Path(r['dosya']).stem}.txt").unlink(missing_ok=True)
                r["not"], r["siniflar"] = "kenarda", ""
                red += 1
            continue
        if k[r["dosya"]].startswith("kabul"):
            temel, _, duz = k[r["dosya"]].partition(";")
            satir = duzelt([l for l in oneri_yolu(r["dosya"]).read_text().splitlines() if l.strip()], duz)
            if not satir:                 # bütün kutular silindi: hedef yok → eğitime alınmaz
                r["not"], r["siniflar"] = "reddedildi", ""
                red += 1
                continue
            yon = temel.partition("_")[2]
            if yon:                       # görüntüyü ve kutuları birlikte düzelt (bir kez: öneri dosyası da güncellenir)
                yol = HAVUZ / "images" / r["dosya"]
                Image.open(yol).transpose(DONDUR[yon]).save(yol, quality=92)
                satir = [kutu_dondur(l, yon) for l in satir]
                oneri_yolu(r["dosya"]).write_text("\n".join(satir))
                k[r["dosya"]] = "kabul"
            (HAVUZ / "labels" / f"{Path(r['dosya']).stem}.txt").write_text("\n".join(satir))
            r["not"] = "dogrulandi"
            r["siniflar"] = "|".join(sorted({HAVUZ_SINIFLAR[int(l.split()[0])] for l in satir},
                                            key=HAVUZ_SINIFLAR.index))
            kabul += 1
        elif k[r["dosya"]] == "kenara":
            r["not"], r["siniflar"] = "kenarda", ""       # eğitime girmez; şüpheli füzeler sonra yeniden incelenir
        else:
            r["not"], r["siniflar"] = "reddedildi", ""
            red += 1
    with open(HAVUZ / "kayit.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=kayit[0].keys())
        w.writeheader()
        w.writerows(kayit)
    print(f"uygulandı: kabul {kabul}, red {red}")


if __name__ == "__main__":
    komut = sys.argv[1]
    if komut == "sayfa":
        sayfa(int(sys.argv[2]))
    elif komut == "karar":
        argumanlar = sys.argv[3:]
        karar(int(sys.argv[2]), {int(x) for x in argumanlar if x.isdigit()},
              {int(x[1:]): x[0].upper() for x in argumanlar if x[:1].upper() in DONDUR and x[1:].isdigit()},
              {int(x[1:]) for x in argumanlar if x[:1].upper() == "K" and x[1:].isdigit()},
              {int(no): [x.split(".", 1)[1] for x in argumanlar if "=" in x and x.split(".")[0] == no]
               for no in {x.split(".")[0] for x in argumanlar if "=" in x}})
    elif komut == "durum":
        durum()
    elif komut == "hepsini_ciz":                  # iş kuyruğu: bütün sayfaları önceden çiz (agent'lar yalnızca okur)
        for n in range((len(adaylar()) + SAYFA - 1) // SAYFA):
            if not (KLASOR / f"sayfa{EK}_{n:04d}.jpg").exists():
                sayfa(n)
    elif komut == "dsayfa":
        dsayfa(int(sys.argv[2]))
    elif komut == "dkarar":                       # dkarar <n> [hatalı no ...]
        dkarar(int(sys.argv[2]), {int(x) for x in sys.argv[3:] if x.isdigit()})
    elif komut == "dhepsini_ciz":
        for n in range((len(dogrulama_listesi()) + DSAYFA - 1) // DSAYFA):
            if not (KLASOR / f"dogrula{EK}_{n:04d}.jpg").exists():
                dsayfa(n)
    elif komut == "uygula":
        uygula()
