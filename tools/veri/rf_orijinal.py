"""
Roboflow augment kardeşleri: aynı orijinal fotoğraftan türetilmiş (döndürülmüş, kırpılmış...) dışa aktarım kopyaları.
pHash/dHash keyfi açılı döndürmeyi yakalayamaz; bu kopyalar ayrı kümeye düşüp benzersiz sayıyı şişirir.
Dışa aktarım zip'lerindeki adlar (<orijinal>_jpg.rf.<özet>.jpg) havuz adına (<kisa>__<özet[:16]>.jpg) eşlenir.

    python rf_orijinal.py      → data/havuz/rf_orijinal.csv (dosya, orijinal)

benzersiz.py ve secim.py aynı orijinali paylaşan dosyaları tek kümeye bağlar.
"""
import csv
import zipfile
from pathlib import Path

HAVUZ = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz")
ISCI = Path(r"C:\Users\Hakan\gozcu_indirme\roboflow")
CIKIS = HAVUZ / "rf_orijinal.csv"


def main():
    satirlar = {}
    for zyol in sorted(ISCI.glob("rf_*_v*.zip")):
        kisa = zyol.stem.rsplit("_v", 1)[0]
        for x in zipfile.ZipFile(zyol).namelist():
            st = Path(x).stem
            if "/images/" in x and ".rf." in st:
                ad = f"{kisa}__{st.split('.rf.')[-1][:16]}.jpg"
                if (HAVUZ / "images" / ad).exists():
                    satirlar[ad] = f"{kisa}:{st.split('.rf.')[0]}"
    with open(CIKIS, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "orijinal"])
        w.writerows(sorted(satirlar.items()))
    print(f"{len(satirlar)} dosya → {len(set(satirlar.values()))} orijinal ({CIKIS.name})")


def kardes_gruplari() -> list[list[str]]:
    """Birden çok havuz dosyası olan orijinallerin dosya listeleri."""
    if not CIKIS.exists():
        return []
    gruplar = {}
    with open(CIKIS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            gruplar.setdefault(r["orijinal"], []).append(r["dosya"])
    return [g for g in gruplar.values() if len(g) > 1]


if __name__ == "__main__":
    main()
