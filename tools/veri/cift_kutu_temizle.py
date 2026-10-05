"""
Tohumlu (insan etiketli) görüntülerde Grounding DINO'nun aynı nesneye eklediği ikinci kutuyu siler (IoU > 0.5).
oneriler5/<ad>.txt: ilk satırlar tohum, sonrakiler GDINO. Yalnızca verilen listedeki görüntüler işlenir.

    python cift_kutu_temizle.py data/havuz/denetim/v2/sayfa_listesi_3.txt
"""
import sys
from pathlib import Path

HAVUZ = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz")


def kutu(l):
    _, x, y, w, h = map(float, l.split()[:5])
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def main():
    dosya = silinen = 0
    for d in Path(sys.argv[1]).read_text().split():
        st = Path(d).stem
        t, o = HAVUZ / "oneriler_tohum" / f"{st}.txt", HAVUZ / "oneriler5" / f"{st}.txt"
        if not t.exists() or not o.exists():
            continue
        ns = len([l for l in t.read_text().splitlines() if l.strip()])
        sat = [l for l in o.read_text().splitlines() if l.strip()]
        tohum = [kutu(l) for l in sat[:ns]]
        ek = [l for l in sat[ns:] if not any(iou(kutu(l), k) > 0.5 for k in tohum)]
        if len(ek) < len(sat) - ns:
            silinen += len(sat) - ns - len(ek)
            dosya += 1
            o.write_text("\n".join(sat[:ns] + ek))
    print(f"{dosya} dosyada {silinen} çift kutu silindi")


if __name__ == "__main__":
    main()
