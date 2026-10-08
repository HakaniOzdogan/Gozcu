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
    POST /api/avci?rapor=<ad>&oturum=<id>&t=<sn>   avcı modu takip motoru (avci_motor.py), oturum başına durumlu
         &ayar=<json>  motor ayarları (Ayar alanları)   &sifirla=1   &sec=<id> elle kilit   &birak=1
GPU'da FP16 (half) çalışır: RTX kartlarda ~1.5-2× hız, doğruluk farkı ihmal edilir.
"""
import json
import mimetypes
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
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
_bolgeciler: dict[str, object] = {}    # avcı motorunun bölgesel taraması (480 px)
_motorlar: dict[str, object] = {}      # oturum → (rapor adı, AvciMotor)
# Bütün GPU işi tek ve kalıcı bir iş parçacığında: ThreadingHTTPServer her isteğe yeni thread açar ve PyTorch
# cuDNN/cuBLAS tutamaçlarını thread başına kurar → her istekte ~2.5 sn (ölçüldü 07/10; aynı thread'de ~11 ms).
# Tek işçi aynı zamanda "GPU'ya aynı anda tek istek" kilidinin yerini tutar.
_gpu_isci = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gpu")


def gpu(fn):
    return _gpu_isci.submit(fn).result()


def raporlar():
    out = []
    for f in sorted(RAPORLAR.glob("*/rapor.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        out.append({"ad": r["ad"], "tarih": r["tarih"], "aciklama": r.get("aciklama", ""),
                    "imgsz": r["imgsz"], "mimari": r.get("mimari", "?"), "map50_95": r["ozet"]["map50_95"]})
    return out


def model_yolu(r: dict, px: int) -> Path:
    """best.pt'nin yanında best_<px>.engine (TensorRT FP16, sabit giriş) varsa onu, yoksa .pt'yi döndürür.
    Üretmek: python degerlendirme\\trt_donustur.py <rapor adı>"""
    pt = KLASOR.parent / r["model"]   # rapor.json proje köküne göreli yol tutar
    trt = pt.with_name(f"{pt.stem}_{px}.engine")
    return trt if trt.exists() else pt


def model_al(ad: str, iz: bool = False, bolge: bool = False):
    """Ayrı örnekler: fotoğraf (predict), izleme (track geri çağrıları), bölgesel tarama (sabit 480 giriş)."""
    hazne = _izleyiciler if iz else _bolgeciler if bolge else _modeller
    if ad not in hazne:
        from ultralytics import YOLO
        r = json.loads((RAPORLAR / ad / "rapor.json").read_text(encoding="utf-8"))
        px = 480 if bolge else r["imgsz"]
        yol = model_yolu(r, px)
        m = YOLO(str(yol), task="detect")
        m.gozcu_trt = yol.suffix == ".engine"          # sabit giriş: imgsz küçültmesi uygulanmaz
        m.predict(np.zeros((px, px, 3), np.uint8), imgsz=px, half=True, verbose=False)  # ısınma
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

    def _avci(self, q, img):
        from avci_motor import AvciMotor, Ayar, yolo_detektorleri
        ad, oturum = q.get("rapor", [""])[0], q.get("oturum", ["0"])[0][:40]
        t = float(q.get("t", [time.perf_counter()])[0])

        def is_():
            iz, imgsz = model_al(ad, True)
            tahmin, _ = model_al(ad, bolge=True)
            kayit = _motorlar.get(oturum)
            if kayit is None or kayit[0] != ad or q.get("sifirla", ["0"])[0] == "1":
                iz.predictor = None                    # ByteTrack'i baştan kur (kimlikler 1'den)
                kayit = (ad, AvciMotor(*yolo_detektorleri(iz, tahmin, imgsz)))
                _motorlar.clear()                      # tek kamera: eski oturumları bırak
                _motorlar[oturum] = kayit
            motor = kayit[1]
            if "ayar" in q:
                motor.ayarla(json.loads(q["ayar"][0]))
            if q.get("birak", ["0"])[0] == "1":
                motor.birak(t)
            if "sec" in q:
                motor.sec(int(q["sec"][0]), t)
            s = time.perf_counter()
            c = motor.isle(img, t)
            c["sure_ms"] = round((time.perf_counter() - s) * 1000, 1)
            return c

        cevap = gpu(is_)
        cevap["genislik"], cevap["yukseklik"] = img.shape[1], img.shape[0]
        self._json(cevap)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path not in ("/api/tahmin", "/api/avci"):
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
        if u.path == "/api/avci":
            return self._avci(q, img)
        def is_():
            model, imgsz = model_al(ad, iz)
            if "imgsz" in q and not model.gozcu_trt:   # 32'nin katı, modelin eğitim boyutunu aşmaz
                imgsz = max(320, min(imgsz, int(q["imgsz"][0]) // 32 * 32))
            t = time.perf_counter()
            if iz:   # persist=False izleyiciyi yeniden kurar → kimlikler 1'den başlar
                r = model.track(img, imgsz=imgsz, conf=conf, iou=iou, half=True, persist=not sifirla, tracker="bytetrack.yaml", verbose=False)[0]
            else:
                r = model.predict(img, imgsz=imgsz, conf=conf, iou=iou, half=True, verbose=False)[0]
            return r, (time.perf_counter() - t) * 1000

        r, ms = gpu(is_)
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
