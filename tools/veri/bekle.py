"""İş kuyruğu için bekleme: verilen dosyaların HER BİRİ verilen metni içerene kadar bekler.

    python tools/veri/bekle.py <dosya> <metin> [<dosya> <metin> ...] [--en-fazla-sa 24]

Metin bulunamadan süre dolarsa 1 ile çıkar (kuyruk işi 'hata' olur, sıradaki işe geçilir).
"""
import sys
import time
from pathlib import Path

arg = sys.argv[1:]
sinir = 24.0
if "--en-fazla-sa" in arg:
    i = arg.index("--en-fazla-sa")
    sinir = float(arg[i + 1])
    arg = arg[:i] + arg[i + 2:]
ciftler = list(zip(arg[0::2], arg[1::2]))
bitis = time.time() + sinir * 3600
while time.time() < bitis:
    hazir = True
    for dosya, metin in ciftler:
        try:
            if metin not in Path(dosya).read_text(encoding="utf-8", errors="ignore"):
                hazir = False
        except OSError:
            hazir = False
    if hazir:
        print("hazır:", ", ".join(d for d, _ in ciftler))
        sys.exit(0)
    time.sleep(30)
print("süre doldu")
sys.exit(1)
