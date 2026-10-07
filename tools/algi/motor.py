"""
Gözcü algı motoru (bilgisayar, v0). Modüler yapı (bkz. hafıza: gozcu-uzaktan-mimari):
  GoruntuKaynagi → Dedektor+Takip (Ultralytics YOLO + ByteTrack) → Kilit (durum makinesi) → olay (dict)
İleride Yayıncı (WebRTC/WebSocket) ve Kontrol (uzaktan komut) aynı olay/komut biçimine bağlanacak.
"""
import time
from dataclasses import dataclass, field

import cv2
import numpy as np
from ultralytics import YOLO

SINIF_ADLARI = {0: "uçak", 1: "helikopter", 2: "İHA", 3: "füze"}


class GoruntuKaynagi:
    """Kamera numarası (0), video dosyası ya da RTSP/HTTP adresi."""

    def __init__(self, kaynak):
        self.kaynak = int(kaynak) if str(kaynak).isdigit() else kaynak
        self.cap = cv2.VideoCapture(self.kaynak, cv2.CAP_DSHOW if isinstance(self.kaynak, int) else cv2.CAP_ANY)
        if isinstance(self.kaynak, int):
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        if not self.cap.isOpened():
            raise RuntimeError(f"Görüntü kaynağı açılamadı: {kaynak}")

    def oku(self):
        ok, kare = self.cap.read()
        return kare if ok else None

    def kapat(self):
        self.cap.release()


@dataclass
class Iz:
    id: int
    sinif: int
    guven: float
    kutu: tuple  # x1, y1, x2, y2 (piksel)
    son: float   # son görülme zamanı (sn)


class Dedektor:
    """YOLO + ByteTrack. Düşük eşikle çalışır; ByteTrack düşük güvenli kutuları mevcut izlere bağlayarak kurtarır."""

    def __init__(self, agirlik, imgsz=960, esik=0.10, cihaz=0):
        self.model = YOLO(agirlik, task="detect")
        self.imgsz, self.esik, self.cihaz = imgsz, esik, cihaz
        self.son_ms = 0.0

    def isle(self, kare) -> list[Iz]:
        t = time.perf_counter()
        r = self.model.track(kare, imgsz=self.imgsz, conf=self.esik, persist=True, tracker="bytetrack.yaml",
                             device=self.cihaz, verbose=False)[0]
        self.son_ms = (time.perf_counter() - t) * 1000
        simdi = time.time()
        izler = []
        if r.boxes is not None and r.boxes.id is not None:
            for k, i, c, g in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.id.cpu().numpy().astype(int),
                                  r.boxes.cls.cpu().numpy().astype(int), r.boxes.conf.cpu().numpy()):
                izler.append(Iz(int(i), int(c), float(g), tuple(map(float, k)), simdi))
        return izler


class Kilit:
    """SERBEST → TAKIP → (merkez bölgede kesintisiz kilit_suresi) KILITLI; görünmezse KAYIP → bırakma."""

    def __init__(self, kilit_suresi=1.0, kayip_suresi=0.3, birakma_suresi=2.0, alan=0.30):
        self.kilit_suresi, self.kayip_suresi, self.birakma_suresi, self.alan = kilit_suresi, kayip_suresi, birakma_suresi, alan
        self.durum, self.hedef = "SERBEST", None
        self._kosul = self._kilit = self._kayip = 0.0
        self.son_iz: Iz | None = None

    def sec(self, iz_id):
        self.hedef, self.durum, self._kosul = iz_id, "TAKIP", time.time()

    def birak(self):
        self.hedef, self.durum, self.son_iz = None, "SERBEST", None

    def ilerleme(self):
        if self.durum == "KILITLI":
            return 1.0
        if self.durum == "TAKIP":
            return min(1.0, (time.time() - self._kosul) / self.kilit_suresi)
        return 0.0

    def kilit_suresi_sn(self):
        return time.time() - self._kilit if self.durum == "KILITLI" else 0.0

    def guncelle(self, izler: list[Iz], gen, yuk):
        if self.hedef is None:
            return
        simdi = time.time()
        iz = next((i for i in izler if i.id == self.hedef), None)
        if iz:
            self.son_iz = iz
        gorunmeyen = simdi - self.son_iz.son if self.son_iz else 1e9
        if self.durum in ("TAKIP", "KILITLI"):
            if gorunmeyen > self.kayip_suresi:
                self.durum, self._kayip = "KAYIP", simdi
                return
            x1, y1, x2, y2 = self.son_iz.kutu
            cx, cy = (x1 + x2) / 2 / gen, (y1 + y2) / 2 / yuk
            merkezde = ((cx - 0.5) ** 2 + (cy - 0.5) ** 2) ** 0.5 <= self.alan
            if self.durum == "TAKIP":
                if not merkezde:
                    self._kosul = simdi
                elif simdi - self._kosul >= self.kilit_suresi:
                    self.durum, self._kilit = "KILITLI", simdi
            elif not merkezde:
                self.durum, self._kosul = "TAKIP", simdi
        elif self.durum == "KAYIP":
            if gorunmeyen <= self.kayip_suresi:
                self.durum, self._kosul = "TAKIP", simdi
            elif simdi - self._kayip > self.birakma_suresi:
                self.birak()

    def olay(self):
        """Yayıncıya gidecek JSON uyumlu kilit olayı."""
        iz = self.son_iz
        return {"tip": "kilit", "durum": self.durum, "iz_id": self.hedef, "kilit_sn": round(self.kilit_suresi_sn(), 2),
                "sinif": SINIF_ADLARI.get(iz.sinif) if iz else None, "guven": round(iz.guven, 3) if iz else None}
