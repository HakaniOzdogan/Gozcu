# Avcı takip motoru — iş durumu (2026-10-08)

YOLO = algılayıcı (seyrek; tam kare / ROI), ViT takipçi + Kalman = her kare. Durum makinesi
ARANIYOR → DOGRULANIYOR → KILITLI ⇄ SUPHELI → KAYIP → ARANIYOR.

## Bitti
- weights/takip/vittrack.onnx — https://github.com/opencv/opencv_zoo/raw/main/models/object_tracking_vittrack/object_tracking_vittrack_2023sep.onnx
- degerlendirme/avci_motor.py — motor, uyarlamalı doğrulama, takipçi önbelleği, sabit ROI giriş boyutu, elle bırakılan cismi konumla izleme
- degerlendirme/sentetik_test.py — sonuçlar raporlar/<model>/takip_testi.json
- panel.py — POST /api/avci; tek kalıcı GPU iş parçacığı (thread başına ~2.4 sn → ~25 ms)
- panel.html — avcı modu "akıllı döngü", ALGILAMA DÖNGÜSÜ ayarları, motor telemetrisi
- Tarayıcı uçtan uca (v1 + v2): KİLİTLİ, 20-25 FPS, YOLO tasarrufu %82-84, X ile bırakma doğru

## Ölçümler (GPU boş, süreklilik %, yalnız YOLO → motor)
| hız px/sn | v1 | v2 |
| 500  | 27 → 100 | 100 → 96.6 |
| 1000 | 12.9 → 67-70 | 29.8 → 54-60 |
| 1600 | 6.7 → 37 | 0 → 26 |
YOLO çağrısı: ~20-30/sn → 2.5-9/sn (1600'de ~15/sn)

## Açık
- [ ] github klonuna kopyala + push — KULLANICIYA SOR (Proje/github/Gozcu; commons_fuze.py KOPYALAMA)
- [x] TensorRT 10.16.1.11 (Python312, tensorrt-cu12) kuruldu; v2: runs/gozcu_v2_l960/best_960.engine + best_480.engine
      (trt_donustur.py). 480: 18.3 → 6.8 ms, 960: 25.9 → 20.7 ms; 60 test görüntüsünde 72 tespitin 71'i aynı, güven farkı 0.015.
      Panel .engine varsa kendiliğinden kullanır. v1 dönüştürülmedi (zaten küçük). Sürücü/TensorRT güncellenirse yeniden üret.
- [x] Avcı modunda Kamera FPS ayarı (10/15/24/30/60): kamera kare hızı + gönderim üst sınırı, telemetride KAMERA / İŞLEME FPS
- [ ] Çok hızlı (>1000 px/sn) hedefte kutu titremesi (kopma 10-20): takipçi bulanıklıkta kayıyor; ileride
      hareket bulanıklığı içeren veriyle eğitim ya da daha yüksek kamera FPS'i
