"""Havuzdaki bir grubu sıralı, numaralı denetim sayfalarına böler (kutular çizili).

    python denetim_sayfasi.py <grup_adı> <kaynak> <dosya_adı_içerir|*>
Çıktı: data/havuz/denetim/<grup>/liste.csv ve sayfa_XXX.jpg (sayfa başına 48)
Reddedilen numaralar sonra data/havuz/denetim/<grup>/red.txt dosyasına yazılır.
"""
import csv
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HAVUZ = Path(__file__).resolve().parents[2] / "data" / "havuz"
RENK = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4"]
KISA = ["savas", "heli", "iha", "fuze", "diger"]

grup, kaynak, icerir = sys.argv[1:4]
cikis = HAVUZ / "denetim" / grup
cikis.mkdir(parents=True, exist_ok=True)
if len(sys.argv) > 4:                       # açık dosya listesi verildiyse onu kullan
    liste = [l.strip() for l in Path(sys.argv[4]).read_text(encoding="utf-8").splitlines() if l.strip()]
else:
    with open(HAVUZ / "kayit.csv", encoding="utf-8", newline="") as f:
        liste = sorted(x["dosya"] for x in csv.DictReader(f)
                       if x["kaynak"] == kaynak and (icerir == "*" or icerir in x["dosya"]))
with open(cikis / "liste.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["no", "dosya"])
    w.writerows(enumerate(liste))

W, H, KOL, SAYFA = 300, 225, 8, 48
for bas in range(0, len(liste), SAYFA):
    parca = liste[bas:bas + SAYFA]
    t = Image.new("RGB", (W * KOL, H * ((len(parca) + KOL - 1) // KOL)), "white")
    for k, ad in enumerate(parca):
        img = Image.open(HAVUZ / "images" / ad).convert("RGB")
        iw, ih = img.size
        d = ImageDraw.Draw(img)
        etiketler = []
        lbl = HAVUZ / "labels" / (Path(ad).stem + ".txt")
        for l in (lbl.read_text().splitlines() if lbl.exists() else []):
            c, cx, cy, bw, bh = l.split()
            cx, cy, bw, bh = float(cx) * iw, float(cy) * ih, float(bw) * iw, float(bh) * ih
            d.rectangle([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], outline=RENK[int(c)],
                        width=max(3, iw // 150))
            etiketler.append(KISA[int(c)])
        img.thumbnail((W, H - 14))
        t.paste(img, ((k % KOL) * W, (k // KOL) * H + 14))
        ImageDraw.Draw(t).text(((k % KOL) * W + 3, (k // KOL) * H),
                               f"#{bas + k} {','.join(sorted(set(etiketler)))}", fill="black")
    t.save(cikis / f"sayfa_{bas:04d}.jpg", quality=85)
print(f"{len(liste)} görüntü → {(len(liste) + SAYFA - 1) // SAYFA} sayfa: {cikis}")
