"""
Havuzun benzersiz sayımı: yakın kopyaları (döndürülmüş/aynalanmış dahil) kümeleyip sınıf başına kaç BENZERSİZ
görüntü olduğunu raporlar. v2 şartı: her sınıfta >= HEDEF benzersiz, etiketi doğrulanmış görüntü.

    python benzersiz.py            → rapor + data/havuz/kumeler_v2.csv (dosya, kume, durum)

Kümeleme secim.py ile aynı kuralı kullanır (pHash VE dHash <= ESIK, varyantlar dahil, video başına 3 kare).
Durumlar:
    dogrulanmis   seçime uygun, etiketli (secim.uygun_mu)
    aday          'etiketsiz' ve öneri kutusu olan (denetim bekliyor)
Bir kümede doğrulanmış görüntü varsa küme o sınıflarda sayılır; adaylar ancak doğrulanmışı olmayan kümelerde
"yeni benzersiz aday" sayılır (zaten bildiğimiz bir görüntünün kopyasını denetlemek boşa iş).
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import secim  # noqa: E402
import rf_orijinal  # noqa: E402

HAVUZ = secim.HAVUZ
HEDEF = 5000
ESIK = 12
ONERI_KLASORLERI = ["oneriler3", "oneriler4", "oneriler5"]   # 3: DVIDS+Roboflow, 4: Commons, 5: Grounding DINO (sonraki üstün)
ADAY_ONCELIK = {"rf_mmp": 0, "rf_karthii": 1, "rf_sanket": 1, "rf_armament": 1, "rf_milbase": 1,
                "rf_ncmulti": 1, "rf_nmissile": 1, "rf_msubset": 1, "rf_milobj": 1, "rf_muhimmat": 1, "rf_floren": 1,
                "dvids": 2, "commons": 3}   # insan etiketi olan önce


def oneri_siniflari() -> dict[str, list[str]]:
    """Önerisi olan aday → önerilen çıkış sınıfları."""
    out = {}
    for k in ONERI_KLASORLERI:
        liste = HAVUZ / k / "liste.csv"
        if not liste.exists():
            continue
        for r in csv.DictReader(open(liste, encoding="utf-8")):
            if int(r["kutu"]) > 0:
                f = HAVUZ / k / f"{Path(r['dosya']).stem}.txt"
                ids = {int(l.split()[0]) for l in f.read_text().splitlines() if l.strip()}
                out[r["dosya"]] = sorted({secim.SINIFLAR[secim.SINIF_ID[i]] for i in ids}, key=secim.SINIFLAR.index)
    # Hazır setlerin insan kutuları (oneriler_tohum) da aday yapar; öneri dosyası varsa o üstündür
    for f in (HAVUZ / "oneriler_tohum").glob("*.txt"):
        ad = f"{f.stem}.jpg"
        if ad in out:
            continue
        ids = {int(l.split()[0]) for l in f.read_text().splitlines() if l.strip()}
        if ids:
            out[ad] = sorted({secim.SINIFLAR[secim.SINIF_ID[i]] for i in ids}, key=secim.SINIFLAR.index)
    return out


def main():
    kayit = list(csv.DictReader(open(HAVUZ / "kayit.csv", encoding="utf-8")))
    ad_k, oi_k = secim.airdefense_kabul(), secim.oi_fuze_kabul()
    oneri = oneri_siniflari()
    durum, sinif = {}, {}
    gdino_islenmis = set()                        # GDINO'nun baktığı (kutu bulsa da bulmasa da) görüntüler
    if (HAVUZ / "oneriler5" / "liste.csv").exists():
        gdino_islenmis = {r["dosya"] for r in csv.DictReader(open(HAVUZ / "oneriler5" / "liste.csv", encoding="utf-8"))}
    for r in kayit:
        if r["not"] == "etiketsiz":
            if r["dosya"] in oneri:
                durum[r["dosya"]], sinif[r["dosya"]] = "aday", oneri[r["dosya"]]
            elif r["dosya"] not in gdino_islenmis:
                # Henüz hiç önerisi yok (ör. yeni DVIDS/Commons): aday say ki temsilci seçilip GDINO'ya gitsin.
                # (Eskiden öneri yoksa aday sayılmıyordu → GDINO da hiç bakmıyordu: kısır döngü, 05/10)
                durum[r["dosya"]], sinif[r["dosya"]] = "aday", []
        elif r["siniflar"] and secim.uygun_mu(r, ad_k, oi_k):
            durum[r["dosya"]], sinif[r["dosya"]] = "dogrulanmis", secim.sinif_listesi(r["siniflar"])

    # video başına en fazla 3 kare (secim.py ile aynı)
    gruplar = defaultdict(list)
    for f in durum:
        g = secim.video_grubu(f)
        if g:
            gruplar[g].append(f)
    for fs in gruplar.values():
        fs.sort(key=lambda x: int(re.search(r"_(\d+)\.jpg$", x).group(1)))
        if len(fs) > secim.VIDEO_SINIRI:
            tut = {fs[round(i * (len(fs) - 1) / (secim.VIDEO_SINIRI - 1))] for i in range(secim.VIDEO_SINIRI)}
            for f in fs:
                if f not in tut:
                    del durum[f]

    z = np.load(HAVUZ / "hash.npz")
    idx = {n: i for i, n in enumerate(z["adlar"])}
    eksik = [f for f in durum if f not in idx]
    if eksik:
        print(f"UYARI: {len(eksik)} görüntünün parmak izi yok (ör. {eksik[:3]}); sayıma alınmadı. "
              "'python yakin_kopya.py hash' çalıştırın.")
        for f in eksik:
            del durum[f]
    adlar = list(durum)
    sec = [idx[f] for f in adlar]
    p, d, pv, dv = z["p"][sec], z["d"][sec], z["pv"][sec], z["dv"][sec]
    ebeveyn = list(range(len(adlar)))

    def bul(x):
        while ebeveyn[x] != x:
            ebeveyn[x] = ebeveyn[ebeveyn[x]]
            x = ebeveyn[x]
        return x

    for i in range(len(adlar) - 1):
        yakin = (np.bitwise_count(p[i] ^ p[i + 1:]) <= ESIK) & (np.bitwise_count(d[i] ^ d[i + 1:]) <= ESIK)
        for v in range(pv.shape[1]):
            yakin |= (np.bitwise_count(pv[i, v] ^ p[i + 1:]) <= ESIK) & (np.bitwise_count(dv[i, v] ^ d[i + 1:]) <= ESIK)
        for j in np.nonzero(yakin)[0]:
            ebeveyn[bul(i)] = bul(i + 1 + j)
        if (i + 1) % 10000 == 0:
            print(f"  kümeleme {i + 1}/{len(adlar)}", flush=True)
    sira = {f: i for i, f in enumerate(adlar)}
    for g in rf_orijinal.kardes_gruplari():          # aynı orijinalin augment kopyaları tek küme
        g = [sira[f] for f in g if f in sira]
        for i in g[1:]:
            ebeveyn[bul(i)] = bul(g[0])
    kumeler = defaultdict(list)
    for i, f in enumerate(adlar):
        kumeler[bul(i)].append(f)

    dogru, aday_yeni, aday_ham = Counter(), Counter(), Counter()
    temsilci_aday = []
    for k, fs in kumeler.items():
        dog = [f for f in fs if durum[f] == "dogrulanmis"]
        if dog:
            for s in {s for f in dog for s in sinif[f]}:
                dogru[s] += 1
            continue
        ad = sorted(fs, key=lambda f: (ADAY_ONCELIK.get(f.split("__")[0], 9), f))
        temsilci_aday.append(ad[0])
        for s in sinif[ad[0]]:
            aday_yeni[s] += 1
    for f in durum:
        if durum[f] == "aday":
            for s in sinif[f]:
                aday_ham[s] += 1

    with open(HAVUZ / "kumeler_v2.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dosya", "kume", "durum", "temsilci_aday"])
        ta = set(temsilci_aday)
        for k, fs in kumeler.items():
            for f in fs:
                w.writerow([f, k, durum[f], int(f in ta)])

    print(f"\n{len(adlar)} görüntü → {len(kumeler)} benzersiz küme")
    print(f"{'sınıf':<12}{'doğrulanmış':>12}{'yeni aday':>11}{'(ham aday)':>12}{'eksik':>8}")
    for s in secim.SINIFLAR:
        print(f"{s:<12}{dogru[s]:>12}{aday_yeni[s]:>11}{aday_ham[s]:>12}{max(0, HEDEF - dogru[s]):>8}")
    print(f"denetlenecek benzersiz aday: {len(temsilci_aday)} "
          f"({dict(Counter(f.split('__')[0] for f in temsilci_aday))})")


if __name__ == "__main__":
    main()
