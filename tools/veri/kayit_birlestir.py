"""
Bekleyen kayıt satırlarını (data/havuz/kayit_bekleyen/*.csv, başlıksız; kayit.csv ile aynı sütun sırası) kayit.csv'ye ekler.
Aynı dosya adı zaten kayıtlıysa satır atlanır. Eklenen bekleyen dosyalar kayit_bekleyen/eklendi/ altına taşınır.
YALNIZCA başka bir kayit.csv yazıcısı (Commons indir, havuz_olustur, denetim uygula) çalışmıyorken çalıştır
(iş kuyruğunda sıralı çalışır).

    python tools/veri/kayit_birlestir.py
"""
import csv
from pathlib import Path

HAVUZ = Path(__file__).resolve().parents[2] / "data" / "havuz"
BEKLEYEN = HAVUZ / "kayit_bekleyen"

with open(HAVUZ / "kayit.csv", encoding="utf-8") as f:
    okuyucu = csv.reader(f)
    baslik = next(okuyucu)
    kayit = list(okuyucu)
var = {r[0] for r in kayit}
dosyalar = sorted(BEKLEYEN.glob("*.csv"))
eklenen = atlanan = 0
for yol in dosyalar:
    with open(yol, encoding="utf-8") as f:
        for r in csv.reader(f):
            if not r or r[0] == "dosya":
                continue
            if len(r) != len(baslik) or r[0] in var:
                atlanan += 1
                continue
            kayit.append(r)
            var.add(r[0])
            eklenen += 1
gecici = HAVUZ / "kayit.csv.tmp"
with open(gecici, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(baslik)
    w.writerows(kayit)
gecici.replace(HAVUZ / "kayit.csv")
(BEKLEYEN / "eklendi").mkdir(exist_ok=True)
for yol in dosyalar:
    yol.replace(BEKLEYEN / "eklendi" / yol.name)
print(f"birleştirildi: {len(dosyalar)} dosya, eklenen {eklenen}, atlanan {atlanan}, toplam {len(kayit)}")
