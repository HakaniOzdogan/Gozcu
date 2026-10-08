"""
Avcı takip motoru: YOLO algılayıcıdır (seyrek), görsel takipçi + Kalman her karede izler.

    ARANIYOR ─(aday)→ DOGRULANIYOR ─(N karede M kez, ort. güven ≥ eşik)→ KILITLI
    KILITLI ─(takipçi emin değil / bölgesel doğrulama 2 kez başarısız)→ SUPHELI
    SUPHELI ─(bölgesel YOLO buldu)→ KILITLI      SUPHELI ─(suphe_sn)→ KAYIP
    KAYIP ─(geniş arama buldu)→ KILITLI          KAYIP ─(birak_sn)→ ARANIYOR

YOLO yalnızca şu anlarda çalışır:
    tam kare  : ARANIYOR/DOGRULANIYOR'da tarama_hz, KILITLI'yken çevre için cevre_hz, KAYIP'ta tarama_hz
    bölge(ROI): KILITLI'yken dogrulama_hz; SUPHELI/KAYIP'ta her kare (pencere hıza ve süreye göre büyür)
Bölgesel YOLO hedefin çevresini kırpıp roi_imgsz'e büyütür: tam kareden ucuzdur, küçük/uzak hedefte daha isabetlidir.

Detektörler dışarıdan verilir (panelde Ultralytics; testte sahte):
    tam_tara(kare, conf, iou)            → [{x1,y1,x2,y2,sinif,ad,guven,id}]   (ByteTrack kimlikli)
    bolge_tara(kirpinti, conf, iou, px)  → [{x1,y1,x2,y2,sinif,ad,guven}]      (kırpıntı koordinatında)
Zaman (t, saniye) çağırandan gelir: testler gerçek saatten bağımsız ve tekrarlanabilir olur.
"""
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

VIT_MODELI = Path(__file__).resolve().parent.parent / "weights" / "takip" / "vittrack.onnx"


@dataclass
class Ayar:
    tarama_hz: float = 5.0         # arama sırasında tam kare YOLO sıklığı
    dogrulama_hz: float = 2.0      # kilitliyken bölgesel YOLO sıklığı
    cevre_hz: float = 1.0          # kilitliyken diğer cisimler için tam kare (0 = kapalı)
    conf: float = 0.35
    iou: float = 0.6
    dogrulama_esik: float = 0.70   # "kesin" sayılmak için ortalama güven
    dogrulama_n: int = 5           # son N taramanın
    dogrulama_m: int = 4           # en az M'sinde görülmeli
    takipci: str = "vit"           # vit | csrt | yok (yok → yalnızca YOLO + Kalman)
    roi_kat: float = 2.5           # bölge = kutunun bu katı
    roi_imgsz: int = 480
    takip_skor_esik: float = 0.30  # ViT güven puanı bunun altındaysa takipçiye güvenme
    suphe_sn: float = 0.6
    birak_sn: float = 3.0
    oto: bool = True
    oncelik: str = "merkez"        # merkez | guven | boyut
    siniflar: list | None = None   # None = hepsi (sınıf adlarıyla)

    def guncelle(self, d: dict):
        for k, v in d.items():
            if hasattr(self, k) and v is not None:
                tur = type(getattr(self, k))
                setattr(self, k, v if tur in (type(None), list) or isinstance(v, tur) else tur(v))


# ---------- Kalman: durum [cx, cy, w, h, vx, vy, vw, vh], hızlar px/sn ----------
class Kalman:
    def __init__(self, kutu, t):
        self.x = np.array([*_merkez(kutu), 0, 0, 0, 0], float)
        s = max(self.x[2], self.x[3])
        self.P = np.diag([s * .1, s * .1, s * .1, s * .1, s * 5, s * 5, s, s]) ** 2
        self.t = t

    def tahmin(self, t):
        dt = t - self.t
        if dt <= 0:
            return
        F = np.eye(8)
        F[range(4), range(4, 8)] = dt
        s = max(self.x[2], self.x[3], 8)
        a = np.array([s * 4, s * 4, s, s]) ** 2           # ani manevra payı (ivme varyansı)
        q = np.zeros((8, 8))
        for i in range(4):
            q[i, i], q[i, i + 4], q[i + 4, i], q[i + 4, i + 4] = dt ** 4 / 4, dt ** 3 / 2, dt ** 3 / 2, dt ** 2
            q[[i, i, i + 4, i + 4], [i, i + 4, i, i + 4]] *= a[i]
        self.x = F @ self.x
        self.x[2:4] = np.maximum(self.x[2:4], 4)
        self.P = F @ self.P @ F.T + q
        self.t = t

    def duzelt(self, kutu, gurultu):
        z = np.array(_merkez(kutu), float)
        H = np.hstack([np.eye(4), np.zeros((4, 4))])
        R = np.diag([gurultu * z[2], gurultu * z[3], gurultu * z[2], gurultu * z[3]]) ** 2
        S = H @ self.P @ H.T + R
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ (z - H @ self.x)
        self.P = (np.eye(8) - K @ H) @ self.P

    @property
    def kutu(self):
        cx, cy, w, h = self.x[:4]
        return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

    @property
    def hiz(self):
        return float(np.hypot(self.x[4], self.x[5]))


def _merkez(k):
    return ((k[0] + k[2]) / 2, (k[1] + k[3]) / 2, k[2] - k[0], k[3] - k[1])


def _kutu(d):
    return (d["x1"], d["y1"], d["x2"], d["y2"])


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def takipci_olustur(tur):
    if tur == "vit" and VIT_MODELI.exists():
        p = cv2.TrackerVit_Params()
        p.net = str(VIT_MODELI)
        return cv2.TrackerVit_create(p)
    if tur in ("vit", "csrt"):                     # ViT modeli yoksa CSRT'ye düş
        return cv2.TrackerCSRT_create()
    return None


class AvciMotor:
    def __init__(self, tam_tara, bolge_tara, ayar: Ayar | None = None):
        self.tam_tara, self.bolge_tara = tam_tara, bolge_tara
        self.ayar = ayar or Ayar()
        self.yoksay: set = set()      # elle bırakılan kimlikler: otomatik kilit almaz
        self._yerel_id = 100000       # ByteTrack kimlik veremeyince (seyrek taramada hızlı cisim) motorun kendi kimliği
        self.sifirla()

    def sifirla(self):
        self.durum = "ARANIYOR"
        self.hedef_id = None
        self.kalman: Kalman | None = None
        self.takipci = None
        self.kanit: deque = deque(maxlen=self.ayar.dogrulama_n)   # (görüldü, güven)
        self.oy: dict = {}            # sınıf adı → güven toplamı (sınıf oylaması)
        self.ad_sinif: dict = {}      # sınıf adı → sınıf no
        self.son_guven = 0.0
        self.son_olcum = 0.0          # hedefin YOLO ya da takipçiyle son görüldüğü an
        self.durum_bas = 0.0
        self.basarisiz = 0            # art arda başarısız bölgesel doğrulama
        self.son_tam = -1e9
        self.son_bolge = -1e9
        self.son_tarama: list = []    # son tam taramanın kutuları (diğer cisimler)
        self.diger_hiz: dict = {}     # id → (t, cx, cy, vx, vy) diğerlerini taramalar arasında öngörmek için
        self.yolo_zaman: deque = deque()
        self.sayac = {"kare": 0, "tam": 0, "bolge": 0}
        self.son_takip_kutu = None   # takipçinin son verdiği kutu (YOLO ile kayma kontrolü için)
        self._bekleyen_kare = False
        self.acil = False             # son doğrulama kayma/kayıp gösterdi → bir sonraki karede yeniden doğrula
        self.birakilan = None         # [Kalman, son görülme] elle bırakılan cisim: kimliği değişse de konumuyla izlenir

    # ---------- dış komutlar ----------
    def ayarla(self, d: dict):
        self.ayar.guncelle(d)
        if self.kanit.maxlen != self.ayar.dogrulama_n:
            self.kanit = deque(self.kanit, maxlen=self.ayar.dogrulama_n)

    def sec(self, id_, t):
        """Elle seçim: kullanıcının kararı doğrulama kuralının yerine geçer → doğrudan kilit."""
        k = next((d for d in self.son_tarama if d.get("id") == id_), None)
        if k is None:
            return
        self.yoksay.discard(id_)
        self.birakilan = None                         # kullanıcı açıkça seçti: bırakma kaydı geçersiz
        self._hedef_kur(k, t, kare=None)
        self.kanit.extend([(True, k["guven"])] * self.ayar.dogrulama_m)
        self._durum("KILITLI", t)

    def birak(self, t, elle=True):
        if elle and self.hedef_id is not None:
            self.yoksay.add(self.hedef_id)
            if self.kalman is not None:              # seyrek taramada ByteTrack aynı cisme yeni kimlik verebilir
                self.birakilan = [self.kalman, t]
        self.hedef_id, self.kalman, self.takipci = None, None, None
        self.kanit.clear()
        self.oy.clear()
        self._durum("ARANIYOR", t)

    # ---------- ana döngü ----------
    def isle(self, kare, t) -> dict:
        a = self.ayar
        H, W = kare.shape[:2]
        self.sayac["kare"] += 1
        yolo, takip_ms, kaynak = None, 0.0, None
        if self.kalman:
            self.kalman.tahmin(t)
        if self._bekleyen_kare and self.takipci is not None:   # elle seçimde takipçi ilk karede kurulur
            self._takipci_kur(kare, self.kalman.kutu)
            self._bekleyen_kare = False

        # 1) takipçi (hedef varken her kare)
        if self.takipci is not None and self.durum in ("DOGRULANIYOR", "KILITLI"):
            s = time.perf_counter()
            ok, b = self.takipci.update(kare)
            takip_ms = (time.perf_counter() - s) * 1000
            skor = self.takipci.getTrackingScore() if hasattr(self.takipci, "getTrackingScore") else (1.0 if ok else 0.0)
            kutu = (b[0], b[1], b[0] + b[2], b[1] + b[3])
            if ok and skor >= a.takip_skor_esik and b[2] > 2 and b[3] > 2 and iou(kutu, self.kalman.kutu) > 0.05:
                self.kalman.duzelt(kutu, 0.10)
                self.son_olcum, self.son_takip_kutu, kaynak = t, kutu, "takip"
            elif self.durum == "KILITLI":
                self._durum("SUPHELI", t)

        # 2) tam kare tarama
        tam_hz = {"ARANIYOR": a.tarama_hz, "DOGRULANIYOR": a.tarama_hz, "KAYIP": a.tarama_hz,
                  "KILITLI": a.cevre_hz, "SUPHELI": 0}[self.durum]
        if tam_hz > 0 and t - self.son_tam >= 1 / tam_hz:
            tarama = self._tam(kare, t)
            yolo = "tam"
            if self.durum == "ARANIYOR":
                self._aday_sec(tarama, W, H, t, kare)
            elif self.durum == "DOGRULANIYOR":
                self._dogrula(tarama, t, kare)
            elif self.durum == "KAYIP":
                k = self._eslesen(tarama, self.kalman.kutu, W * 0.25)
                if k:
                    self._yakala(k, t, kare, 0.05)
                    kaynak = "tam"
            elif self.durum == "KILITLI" and self.kalman:   # çevre taraması hedefi de görürse ölçüm olarak kullan
                k = self._eslesen(tarama, self.kalman.kutu, 0)
                if k:
                    self._olcum(k, t, kare, 0.05)

        # 3) bölgesel YOLO (uyarlamalı: takipçi kaymışsa ya da hedef bulunamadıysa bir sonraki karede yine)
        if yolo is None and self.kalman is not None:
            gerek = self.durum in ("SUPHELI", "KAYIP") or (self.durum in ("KILITLI", "DOGRULANIYOR") and (
                self.acil or t - self.son_bolge >= 1 / max(a.dogrulama_hz, 0.01)))
            if gerek:
                yolo = "bolge"
                k = self._bolge(kare, t)
                if self.durum == "DOGRULANIYOR":
                    self._kanit(k, t, kare)
                elif k:
                    if self.durum == "KILITLI":
                        self._olcum(k, t, kare, 0.05)
                    else:
                        self._yakala(k, t, kare, 0.05)
                    self.basarisiz, kaynak = 0, "bolge"
                elif self.durum == "KILITLI":
                    self.basarisiz += 1
                    self.acil = True
                    if self.basarisiz >= 2:
                        self._durum("SUPHELI", t)

        # 4) zaman aşımları
        if self.durum == "SUPHELI" and t - self.son_olcum > a.suphe_sn:
            self._durum("KAYIP", t)
        if self.durum == "KAYIP" and t - self.son_olcum > a.birak_sn:
            self.birak(t, elle=False)
        if self.durum == "DOGRULANIYOR" and self.takipci is None and t - self.son_olcum > a.birak_sn:
            self.birak(t, elle=False)

        return self._cevap(t, yolo, takip_ms, kaynak or ("tahmin" if self.kalman else None))

    # ---------- iç adımlar ----------
    def _durum(self, d, t):
        if d != self.durum:
            self.durum, self.durum_bas = d, t

    def _yolo_say(self, tur, t):
        self.sayac[tur] += 1
        self.yolo_zaman.append(t)

    def _tam(self, kare, t):
        a = self.ayar
        tarama = self.tam_tara(kare, a.conf, a.iou)
        self.son_tam = t
        self._yolo_say("tam", t)
        for d in tarama:
            self.ad_sinif[d["ad"]] = d["sinif"]
            if d.get("id") is None:
                continue
            cx, cy, _, _ = _merkez(_kutu(d))
            o = self.diger_hiz.get(d["id"])
            vx = vy = 0.0
            if o and 0 < t - o[0] < 2:
                vx, vy = (cx - o[1]) / (t - o[0]), (cy - o[2]) / (t - o[0])
            self.diger_hiz[d["id"]] = (t, cx, cy, vx, vy)
        self.son_tarama = tarama
        return tarama

    def _bolge(self, kare, t):
        """Hedefin öngörülen yeri çevresini kırp, büyüterek tara; kare koordinatında en iyi eşleşmeyi döndür."""
        a = self.ayar
        H, W = kare.shape[:2]
        cx, cy, w, h = _merkez(self.kalman.kutu)
        kayip_sure = max(0.0, t - self.son_olcum)
        boy = max(w, h) * a.roi_kat + self.kalman.hiz * kayip_sure * 2       # hızlı cisimde pencere büyür
        if self.durum == "KAYIP":
            boy *= 1.5 + kayip_sure
        boy = int(min(max(boy, 160), max(W, H)))
        x1, y1 = int(np.clip(cx - boy / 2, 0, max(0, W - boy))), int(np.clip(cy - boy / 2, 0, max(0, H - boy)))
        x2, y2 = min(W, x1 + boy), min(H, y1 + boy)
        # Sabit giriş boyutu: kırpıntı roi_imgsz×roi_imgsz kareye ölçeklenip dolgulanır. Kenarda kalan (kare olmayan)
        # kırpıntılar YOLO'ya her seferinde yeni şekil olarak gitseydi GPU her şekil için ~2 sn çekirdek ayarı yapıyordu.
        kirp = kare[y1:y2, x1:x2]
        px = a.roi_imgsz
        olcek = px / max(kirp.shape[:2])
        tuval = np.full((px, px, 3), 114, np.uint8)
        kh, kw = round(kirp.shape[0] * olcek), round(kirp.shape[1] * olcek)
        tuval[:kh, :kw] = cv2.resize(kirp, (kw, kh), interpolation=cv2.INTER_LINEAR if olcek > 1 else cv2.INTER_AREA)
        bulunan = self.bolge_tara(tuval, min(a.conf, 0.25), a.iou, px)
        self.son_bolge = t
        self._yolo_say("bolge", t)
        for d in bulunan:
            d["x1"] = d["x1"] / olcek + x1; d["x2"] = d["x2"] / olcek + x1
            d["y1"] = d["y1"] / olcek + y1; d["y2"] = d["y2"] / olcek + y1
            self.ad_sinif[d["ad"]] = d["sinif"]
        self.son_pencere = (x1, y1, x2, y2)
        return self._eslesen(bulunan, self.kalman.kutu, boy)

    def _eslesen(self, adaylar, beklenen, mesafe):
        """Beklenen kutuya en çok örtüşen; örtüşme yoksa mesafe içindeki en yakın. Oylanan sınıf öne çıkar."""
        if not adaylar:
            return None
        sinif = self._sinif()
        bcx, bcy, bw, bh = _merkez(beklenen)

        def puan(d):
            o = iou(_kutu(d), beklenen)
            cx, cy, _, _ = _merkez(_kutu(d))
            m = np.hypot(cx - bcx, cy - bcy)
            return o * 2 + (0.3 if d["ad"] == sinif else 0) + d["guven"] * 0.3 - m / max(bw, bh, 1) * 0.1, o, m

        en = max(adaylar, key=lambda d: puan(d)[0])
        _, o, m = puan(en)
        return en if o > 0.1 or (mesafe and m < mesafe) else None

    def _aday_sec(self, tarama, W, H, t, kare):
        a = self.ayar
        if self.birakilan:                           # elle bırakılan cismi izle ve aday dışı tut
            kf, son = self.birakilan
            kf.tahmin(t)
            k = self._eslesen(tarama, kf.kutu, max(kf.x[2], kf.x[3]) * 1.5 + kf.hiz / max(a.tarama_hz, 0.1))
            if k:
                kf.duzelt(_kutu(k), 0.05)
                self.birakilan[1] = t
                if k.get("id") is not None:
                    self.yoksay.add(k["id"])
            elif t - son > a.birak_sn * 2:
                self.birakilan = None
            if self.birakilan:   # aynı cismin üstündeki ikincil kutular da (ör. düşük güvenli başka sınıf) aday olmasın
                bk = kf.kutu
                tarama = [d for d in tarama if d is not k and iou(_kutu(d), bk) < 0.2
                          and not (bk[0] <= (d["x1"] + d["x2"]) / 2 <= bk[2] and bk[1] <= (d["y1"] + d["y2"]) / 2 <= bk[3])]
        adaylar = [d for d in tarama if d.get("id") not in self.yoksay
                   and d["guven"] >= a.conf and (not a.siniflar or d["ad"] in a.siniflar)]
        if not adaylar or not a.oto:
            return
        anahtar = {"guven": lambda d: -d["guven"],
                   "boyut": lambda d: -(d["x2"] - d["x1"]) * (d["y2"] - d["y1"])}.get(
            a.oncelik, lambda d: np.hypot((d["x1"] + d["x2"]) / 2 - W / 2, (d["y1"] + d["y2"]) / 2 - H / 2))
        k = min(adaylar, key=anahtar)
        if k.get("id") is None:
            self._yerel_id += 1
            k = {**k, "id": self._yerel_id}
        self._hedef_kur(k, t, kare)
        self.kanit.append((True, k["guven"]))
        self._durum("DOGRULANIYOR", t)

    def _dogrula(self, tarama, t, kare):
        a = self.ayar
        H, W = kare.shape[:2]
        k = next((d for d in tarama if d.get("id") == self.hedef_id), None)             or self._eslesen(tarama, self.kalman.kutu, max(W, H) * 0.15 + self.kalman.hiz / max(a.tarama_hz, 0.1))
        self._kanit(k, t, kare)

    def _kanit(self, k, t, kare):
        """Doğrulama kanıtı (tam kare ya da bölgesel tarama): N'de M kuralı + ortalama güven."""
        a = self.ayar
        self.kanit.append((k is not None, k["guven"] if k else 0.0))
        if k:
            self._olcum(k, t, kare, 0.05)
        gorulen = [g for v, g in self.kanit if v]
        if len(gorulen) >= a.dogrulama_m and np.mean(gorulen) >= a.dogrulama_esik:
            self._durum("KILITLI", t)
        elif sum(not v for v, _ in self.kanit) > a.dogrulama_n - a.dogrulama_m:
            self.birak(t, elle=False)                                   # M'ye artık ulaşamaz: tutarsız aday, aramaya dön

    def _hedef_kur(self, k, t, kare):
        self.hedef_id = k["id"]
        self.kalman = Kalman(_kutu(k), t)
        self.kanit.clear()
        self.oy = {k["ad"]: k["guven"]}
        self.son_guven, self.son_olcum, self.basarisiz = k["guven"], t, 0
        self.takipci = self._takipci_al()
        if self.takipci is not None:
            if kare is not None:
                self._takipci_kur(kare, _kutu(k))
            else:
                self._bekleyen_kare = True

    def _takipci_kur(self, kare, kutu):
        H, W = kare.shape[:2]
        x1, y1 = max(0, int(kutu[0])), max(0, int(kutu[1]))
        x2, y2 = min(W - 1, int(kutu[2])), min(H - 1, int(kutu[3]))
        if x2 - x1 < 4 or y2 - y1 < 4:
            return
        self.takipci = self._takipci_al()
        if self.takipci is not None:
            self.takipci.init(kare, (x1, y1, x2 - x1, y2 - y1))
            self.son_takip_kutu = (x1, y1, x2, y2)

    def _takipci_al(self):
        """Takipçi nesnesi türüne göre bir kez oluşturulur (ViT ağı yüklemek ~50 ms); yeniden kurmak yalnızca init (~0 ms)."""
        if not hasattr(self, "_takipciler"):
            self._takipciler = {}
        tur = self.ayar.takipci
        if tur not in self._takipciler:
            self._takipciler[tur] = takipci_olustur(tur)
        return self._takipciler[tur]

    def _olcum(self, k, t, kare, gurultu):
        """YOLO ölçümü: Kalman'ı düzelt, sınıf oyunu güncelle, takipçi kaymışsa YOLO kutusuyla yeniden kur."""
        self.kalman.duzelt(_kutu(k), gurultu)
        self.oy[k["ad"]] = self.oy.get(k["ad"], 0.0) * 0.95 + k["guven"]
        self.son_guven, self.son_olcum = k["guven"], t
        kaydi = self.son_takip_kutu is None or iou(_kutu(k), self.son_takip_kutu) < 0.6
        if self.takipci is not None and kare is not None and kaydi:
            self._takipci_kur(kare, _kutu(k))
        self.acil = kaydi and self.takipci is not None

    def _yakala(self, k, t, kare, gurultu):
        """ŞÜPHELİ/KAYIP'tan geri dönüş."""
        if self.durum == "KAYIP":                                        # uzun kayıpta hız tahmini bayattır
            self.kalman = Kalman(_kutu(k), t)
        self._olcum(k, t, kare, gurultu)
        if self.ayar.takipci != "yok" and kare is not None:          # takipçinin içi bayat: her zaman yeniden kur
            self._takipci_kur(kare, _kutu(k))
        self.basarisiz = 0
        self._durum("KILITLI", t)

    def _sinif(self):
        return max(self.oy, key=self.oy.get) if self.oy else None

    def _cevap(self, t, yolo, takip_ms, kaynak):
        while self.yolo_zaman and t - self.yolo_zaman[0] > 2:
            self.yolo_zaman.popleft()
        kutular = []
        hedef = None
        if self.kalman is not None:
            x1, y1, x2, y2 = self.kalman.kutu
            ad = self._sinif()
            hedef = {"id": self.hedef_id, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "ad": ad,
                     "sinif": self.ad_sinif.get(ad, 0), "guven": round(self.son_guven, 3), "kaynak": kaynak, "hedef": True}
            kutular.append(hedef)
        for d in self.son_tarama:                                        # diğer cisimler: son taramadan öngörülerek
            if d.get("id") == self.hedef_id or (hedef and iou(_kutu(d), _kutu(hedef)) > 0.3):
                continue
            o = self.diger_hiz.get(d.get("id"))
            dx = dy = 0.0
            if o:
                dt = min(t - o[0], 1.0)
                dx, dy = o[3] * dt, o[4] * dt
            kutular.append({**d, "x1": d["x1"] + dx, "x2": d["x2"] + dx, "y1": d["y1"] + dy, "y2": d["y2"] + dy})
        gorulen = [g for v, g in self.kanit if v]
        n = self.sayac["kare"]
        return {"durum": self.durum, "hedef": hedef, "kutular": kutular, "yolo": yolo,
                "takip_ms": round(takip_ms, 1), "durum_sn": round(t - self.durum_bas, 2),
                "dogrulama": {"gorulen": len(gorulen), "m": self.ayar.dogrulama_m, "n": self.ayar.dogrulama_n,
                              "ort_guven": round(float(np.mean(gorulen)), 3) if gorulen else 0.0},
                "istat": {"kare": n, "yolo_tam": self.sayac["tam"], "yolo_bolge": self.sayac["bolge"],
                          "yolo_hz": round(len(self.yolo_zaman) / 2, 1),
                          "tasarruf": round(100 * (1 - (self.sayac["tam"] + self.sayac["bolge"]) / max(n, 1)), 1)}}


def yolo_detektorleri(iz_model, tahmin_model, imgsz, half=True):
    """Ultralytics modellerinden motorun beklediği iki fonksiyonu üretir.
    iz_model: ByteTrack kimlikleri için (track, persist); tahmin_model: bölgesel tarama için (predict) — ayrı örnekler,
    çünkü track() modele geri çağrı ekler ve aynı örnekte predict sonuçlarını etkiler."""
    def _liste(r, kimlik):
        b = r.boxes
        idler = b.id.int().tolist() if (kimlik and b.id is not None) else [None] * len(b)
        return [{"x1": k[0], "y1": k[1], "x2": k[2], "y2": k[3], "sinif": int(c), "ad": r.names[int(c)],
                 "guven": round(g, 3), "id": i}
                for k, c, g, i in zip(b.xyxy.tolist(), b.cls.tolist(), b.conf.tolist(), idler)]

    def tam_tara(kare, conf, iou):
        r = iz_model.track(kare, imgsz=imgsz, conf=conf, iou=iou, half=half, persist=True, tracker="bytetrack.yaml", verbose=False)[0]
        return _liste(r, True)

    def bolge_tara(kirp, conf, iou, px):
        r = tahmin_model.predict(kirp, imgsz=min(px, imgsz), conf=conf, iou=iou, half=half, verbose=False)[0]
        return _liste(r, False)

    return tam_tara, bolge_tara
