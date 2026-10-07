"""
Bilgisayarda canlı Gözcü demosu (v2 modeli).

    python tools/algi/demo.py                       # bilgisayar kamerası
    python tools/algi/demo.py --kaynak video.mp4    # video dosyası
    python tools/algi/demo.py --kaynak rtsp://...   # IP kamera

Fare: hedefe sol tık = kilitlen, sağ tık = bırak.  Klavye: q/Esc çıkış, r kayıt aç/kapa.
"""
import argparse
import math
import time
from pathlib import Path

import cv2

from motor import SINIF_ADLARI, Dedektor, GoruntuKaynagi, Kilit

RENK_SINIF = {0: (250, 165, 96), 1: (60, 146, 251), 2: (153, 211, 52), 3: (113, 113, 248)}   # BGR
RENK_KILIT = {"SERBEST": (165, 152, 139), "TAKIP": (11, 158, 245), "KILITLI": (94, 197, 34), "KAYIP": (68, 68, 239)}
AD_KILIT = {"SERBEST": "HEDEF SECILMEDI", "TAKIP": "TAKIP", "KILITLI": "KILITLI", "KAYIP": "HEDEF KAYIP"}
PROJE = Path(__file__).resolve().parents[2]


def yazi(img, metin, xy, olcek=0.6, renk=(230, 237, 243), kalin=1):
    cv2.putText(img, metin, xy, cv2.FONT_HERSHEY_SIMPLEX, olcek, (11, 15, 20), kalin + 3, cv2.LINE_AA)
    cv2.putText(img, metin, xy, cv2.FONT_HERSHEY_SIMPLEX, olcek, renk, kalin, cv2.LINE_AA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaynak", default="0")
    motor_dosyasi = PROJE / "mobil/modeller/gozcu_v2_l960.engine"     # TensorRT FP16: ~27 ms (PyTorch ~65 ms)
    ap.add_argument("--agirlik", default=str(motor_dosyasi if motor_dosyasi.exists() else PROJE / "runs/gozcu_v2_l960/best.pt"))
    ap.add_argument("--imgsz", type=int, default=960)
    a = ap.parse_args()

    kaynak = GoruntuKaynagi(a.kaynak)
    dedektor = Dedektor(a.agirlik, imgsz=a.imgsz)
    kilit = Kilit()
    izler = []
    kayit = None
    pencere = "Gozcu v2"
    cv2.namedWindow(pencere, cv2.WINDOW_NORMAL)

    def fare(olay, x, y, *_):
        if olay == cv2.EVENT_LBUTTONDOWN:
            icinde = [i for i in izler if i.kutu[0] <= x <= i.kutu[2] and i.kutu[1] <= y <= i.kutu[3]]
            aday = min(icinde, key=lambda i: (i.kutu[2] - i.kutu[0]) * (i.kutu[3] - i.kutu[1])) if icinde else \
                min(izler, key=lambda i: math.hypot((i.kutu[0] + i.kutu[2]) / 2 - x, (i.kutu[1] + i.kutu[3]) / 2 - y), default=None)
            if aday:
                kilit.sec(aday.id)
        elif olay == cv2.EVENT_RBUTTONDOWN:
            kilit.birak()
    cv2.setMouseCallback(pencere, fare)

    fps, sayac, t0 = 0.0, 0, time.time()
    while True:
        kare = kaynak.oku()
        if kare is None:
            break
        y, g = kare.shape[:2]
        izler = dedektor.isle(kare)
        kilit.guncelle(izler, g, y)

        cizim = kare.copy()
        for iz in izler:
            x1, y1, x2, y2 = map(int, iz.kutu)
            hedef = iz.id == kilit.hedef
            renk = RENK_KILIT[kilit.durum] if hedef else RENK_SINIF.get(iz.sinif, (200, 200, 200))
            cv2.rectangle(cizim, (x1, y1), (x2, y2), renk, 3 if hedef else 2, cv2.LINE_AA)
            yazi(cizim, f"#{iz.id} {SINIF_ADLARI.get(iz.sinif, '?')} {iz.guven:.2f}".replace("İ", "I").replace("ç", "c").replace("ü", "u"),
                 (x1, max(18, y1 - 6)), 0.5, renk)
            if hedef:
                m = ((x1 + x2) // 2, (y1 + y2) // 2)
                r = max(x2 - x1, y2 - y1) // 2 + 18
                cv2.ellipse(cizim, m, (r, r), -90, 0, 360 * kilit.ilerleme(), RENK_KILIT[kilit.durum], 4, cv2.LINE_AA)
        # nişangâh
        m = (g // 2, y // 2)
        cv2.circle(cizim, m, 22, (238, 211, 34), 1, cv2.LINE_AA)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cv2.line(cizim, (m[0] + dx * 16, m[1] + dy * 16), (m[0] + dx * 34, m[1] + dy * 34), (238, 211, 34), 1, cv2.LINE_AA)

        sayac += 1
        if time.time() - t0 >= 1:
            fps, sayac, t0 = sayac / (time.time() - t0), 0, time.time()
        yazi(cizim, f"FPS {fps:4.1f}   model {dedektor.son_ms:5.1f} ms   iz {len(izler)}", (14, 28))
        durum = kilit.durum
        alt = AD_KILIT[durum] + (f"  {kilit.kilit_suresi_sn():.1f} sn" if durum == "KILITLI" else "")
        yazi(cizim, alt, (14, y - 18), 0.8, RENK_KILIT[durum], 2)
        if kayit is not None:
            kayit.write(cizim)
            cv2.circle(cizim, (g - 24, 24), 8, (68, 68, 239), -1)
        cv2.imshow(pencere, cizim)

        tus = cv2.waitKey(1) & 0xFF
        if tus in (ord("q"), 27):
            break
        if tus == ord("r"):
            if kayit is None:
                yol = PROJE / f"degerlendirme/demo_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
                kayit = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"mp4v"), 25, (g, y))
                print("kayıt:", yol)
            else:
                kayit.release(); kayit = None
    if kayit is not None:
        kayit.release()
    kaynak.kapat()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
