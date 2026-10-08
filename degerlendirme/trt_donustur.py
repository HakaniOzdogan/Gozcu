"""
Raporu olan modeli TensorRT FP16 motorlarına çevirir; panel varsa bunları kendiliğinden kullanır.

    python degerlendirme\\trt_donustur.py v2          → best_960.engine (tam kare, fotoğraf) + best_480.engine (bölgesel tarama)
    python degerlendirme\\trt_donustur.py v1 --olc    → yalnızca hız karşılaştırması (.pt ↔ .engine)

Motorlar GPU'ya ve TensorRT sürümüne özeldir: başka bilgisayarda / sürücü güncellemesinden sonra yeniden üretin.
Paneli dönüştürmeden önce kapatın (4 GB GPU belleği dönüştürme sırasında dolabilir).
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

KLASOR = Path(__file__).resolve().parent


def olc(yol: Path, px: int, n=30):
    from ultralytics import YOLO
    m = YOLO(str(yol), task="detect")
    img = (np.random.rand(720, 1280, 3) * 255).astype(np.uint8)
    for _ in range(5):
        m.predict(img, imgsz=px, half=True, verbose=False)
    s = time.perf_counter()
    for _ in range(n):
        m.predict(img, imgsz=px, half=True, verbose=False)
    return (time.perf_counter() - s) / n * 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ad")
    ap.add_argument("--olc", action="store_true", help="dönüştürme yapma, yalnızca ölç")
    ap.add_argument("--px", type=int, help="yalnızca bu giriş boyutu (ör. yarıda kalan 480)")
    a = ap.parse_args()
    from ultralytics import YOLO
    r = json.loads((KLASOR / "raporlar" / a.ad / "rapor.json").read_text(encoding="utf-8"))
    pt = KLASOR.parent / r["model"]   # rapor.json proje köküne göreli yol tutar
    for px in ([a.px] if a.px else dict.fromkeys((r["imgsz"], 480))):
        hedef = pt.with_name(f"{pt.stem}_{px}.engine")
        if not a.olc:
            s = time.time()
            cikti = Path(YOLO(str(pt)).export(format="engine", imgsz=px, half=True, device=0, workspace=2, verbose=False))
            cikti.replace(hedef)
            onnx = cikti.with_suffix(".onnx")
            if onnx.exists():
                onnx.unlink()
            print(f"{hedef.name}: {hedef.stat().st_size / 1e6:.0f} MB, {time.time() - s:.0f} sn", flush=True)
        if hedef.exists():
            print(f"  {px} px  .pt FP16 {olc(pt, px):.1f} ms/kare  →  TensorRT {olc(hedef, px):.1f} ms/kare", flush=True)


if __name__ == "__main__":
    main()
