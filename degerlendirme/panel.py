"""
Model değerlendirme paneli — yerel web ekranı (ek paket gerektirmez).

    python degerlendirme\\panel.py [port] [--tarayicisiz]    → http://127.0.0.1:8765

Uç noktalar:
    GET  /                          panel.html
    GET  /api/raporlar              rapor listesi (degerlendirme/raporlar/*/rapor.json)
    GET  /raporlar/<ad>/<dosya>     rapor dosyaları (json, görseller)
    POST /api/tahmin?rapor=<ad>&conf=0.25   gövde = görüntü baytları → tespitler (JSON)
         &iz=1        kamera: ByteTrack ile kareler arası izleme, her kutuya kalıcı "id"
         &sifirla=1   izlemeyi baştan başlat (kamera her açıldığında)
         &iou=0.7     NMS örtüşme eşiği
         &imgsz=640   giriş boyutu (yalnızca küçültülebilir; kamerada hız için)
GPU'da FP16 (half) çalışır: RTX kartlarda ~1.5-2× hız, doğruluk farkı ihmal edilir.
"""
import json
import mimetypes
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import cv2
import numpy as np

KLASOR = Path(__file__).resolve().parent
RAPORLAR = KLASOR / "raporlar"
PORT = 8765
EN_BUYUK_GOVDE = 25 * 1024 * 1024

_modeller: dict[str, object] = {}
_izleyiciler: dict[str, object] = {}   # izleme ayrı örnekte: track() geri çağrıları fotoğraf tahminini etkilemesin
_kilit = threading.Lock()


def raporlar():
    out = []
    for f in sorted(RAPORLAR.glob("*/rapor.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        out.append({"ad": r["ad"], "tarih": r["tarih"], "aciklama": r.get("aciklama", ""),
                    "imgsz": r["imgsz"], "mimari": r.get("mimari", "?"), "map50_95": r["ozet"]["map50_95"]})
    return out


def model_al(ad: str, iz: bool = False):
    hazne = _izleyiciler if iz else _modeller
    if ad not in hazne:
        from ultralytics import YOLO
        r = json.loads((RAPORLAR / ad / "rapor.json").read_text(encoding="utf-8"))
        m = YOLO(r["model"])
        m.predict(np.zeros((r["imgsz"], r["imgsz"], 3), np.uint8), imgsz=r["imgsz"], half=True, verbose=False)  # ısınma
        hazne[ad] = (m, r["imgsz"])
    return hazne[ad]


class Isleyici(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _gonder(self, kod: int, govde: bytes, tur: str):
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _json(self, veri, kod=200):
        self._gonder(kod, json.dumps(veri, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        yol = unquote(urlparse(self.path).path)
        if yol in ("/", "/index.html"):
            return self._gonder(200, (KLASOR / "panel.html").read_bytes(), "text/html; charset=utf-8")
        if yol == "/api/raporlar":
            return self._json(raporlar())
        if yol.startswith("/raporlar/"):
            hedef = (RAPORLAR / yol[len("/raporlar/"):]).resolve()
            if RAPORLAR.resolve() in hedef.parents and hedef.is_file():   # klasör dışına çıkışı engelle
                tur = mimetypes.guess_type(hedef.name)[0] or "application/octet-stream"
                return self._gonder(200, hedef.read_bytes(), tur)
        self._json({"hata": "bulunamadı"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path != "/api/tahmin":
            return self._json({"hata": "bulunamadı"}, 404)
        q = parse_qs(u.query)
        ad = q.get("rapor", [""])[0]
        conf = float(q.get("conf", ["0.25"])[0])
        iou = min(0.95, max(0.1, float(q.get("iou", ["0.7"])[0])))   # NMS örtüşme eşiği
        iz = q.get("iz", ["0"])[0] == "1"
        sifirla = q.get("sifirla", ["0"])[0] == "1"
        uzunluk = int(self.headers.get("Content-Length", 0))
        if not (RAPORLAR / ad / "rapor.json").exists():
            return self._json({"hata": f"rapor yok: {ad}"}, 400)
        if not 0 < uzunluk <= EN_BUYUK_GOVDE:
            return self._json({"hata": "görüntü boyutu geçersiz"}, 400)
        img = cv2.imdecode(np.frombuffer(self.rfile.read(uzunluk), np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return self._json({"hata": "görüntü çözülemedi"}, 400)
        with _kilit:                                   # GPU'ya aynı anda tek istek
            model, imgsz = model_al(ad, iz)
            if "imgsz" in q:   # 32'nin katı, modelin eğitim boyutunu aşmaz
                imgsz = max(320, min(imgsz, int(q["imgsz"][0]) // 32 * 32))
            t = time.perf_counter()
            if iz:   # persist=False izleyiciyi yeniden kurar → kimlikler 1'den başlar
                r = model.track(img, imgsz=imgsz, conf=conf, iou=iou, half=True, persist=not sifirla, tracker="bytetrack.yaml", verbose=False)[0]
            else:
                r = model.predict(img, imgsz=imgsz, conf=conf, iou=iou, half=True, verbose=False)[0]
            ms = (time.perf_counter() - t) * 1000
        idler = r.boxes.id.int().tolist() if r.boxes.id is not None else [None] * len(r.boxes)
        kutular = [{"x1": b[0], "y1": b[1], "x2": b[2], "y2": b[3], "sinif": int(c), "ad": r.names[int(c)],
                    "guven": round(s, 3), "id": i}
                   for b, c, s, i in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist(), idler)]
        self._json({"genislik": img.shape[1], "yukseklik": img.shape[0], "kutular": kutular,
                    "sure_ms": round(ms, 1), "model_ms": {k: round(v, 1) for k, v in r.speed.items()}})


def main():
    port = next((int(x) for x in sys.argv[1:] if x.isdigit()), PORT)
    sunucu = ThreadingHTTPServer(("127.0.0.1", port), Isleyici)
    adres = f"http://127.0.0.1:{port}"
    print(f"Gözcü değerlendirme paneli: {adres}  (kapatmak için Ctrl+C)", flush=True)
    if "--tarayicisiz" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(adres)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
