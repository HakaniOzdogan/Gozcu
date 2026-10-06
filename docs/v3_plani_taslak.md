# Gözcü v3 planı (taslak, 06/10/2026)

Bu taslak v2 eğitimi sürerken hazırlandı. Kesinleşmesi için v2'nin hata analizi gerekiyor (aşağıda "v2 bitince" bölümü).

## v2 veri setinin ölçülen zayıflıkları

| Bulgu | Sayı | Etkisi |
|---|---|---|
| Arka plan (hedefsiz) görüntü | **0** | Model "gökyüzünde bir şey varsa hedeftir" diye öğrenir. Kuş, bulut, balon, uçurtma, sokak lambası yanlış alarm verir. |
| İHA kaynağı | train'deki ~5.100 İHA görüntüsünün **4.676'sı tek set (seraphim)** | Tek bir çekim tarzına ezber; başka drone/arka planda düşer. |
| Uçak kaynağı | ~3.100 uçak görüntüsünün **2.779'u kaggle_askeri** | Aynı risk: tek kaynak, tek bakış. |
| Füze | Müze, sergi, fırlatma ağırlıklı (commons, rf_*, dvids) | Havada, uzakta, gökyüzüne karşı füze az. |
| Küçük kutu (<%1 alan) | uçak %30, İHA %34, füze %18, heli %15 | Telefonla uzak hedefte asıl zor durum bu; 960 px yardımcı ama yeterli olmayabilir. |
| Eşitleme kaybı | Kutu eşitleme füze/heli'ye (6.842) bağlı; uçak/İHA verisinin %60'ı eğitime giremedi | Füze ve heli artarsa bütün sınıflar büyür. |
| 2. göz hata oranı | turlarda %8–43 | Etiket gürültüsü hâlâ var; insan setlerinde (seraphim, kaggle) kutusuz hedef olabilir. |

## Öncelik sırası (beklenen kazanç / maliyet)

1. **Hedefsiz arka plan görüntüleri (%10–15)** — kuş, bulut, boş gökyüzü, balon, uçurtma, rüzgâr gülü, direk, böcek. Yanlış alarmı en ucuz düşüren adım. Kaynak: Open Images (Bird, Kite, Balloon, Cloud), Commons. Etiket gerekmez; yalnızca hedef OLMADIĞI doğrulanır.
2. **Saha test seti (gerçek hedef)** — kullanıcının telefonuyla çekilmiş, gökyüzüne karşı uçak/heli/drone videoları (+ füze için gerçek atış videolarından kareler). v3'ün asıl başarı ölçütü bu set olmalı; şimdiki test seti eğitimle aynı kaynaklardan.
3. **Füze ve helikopter artırımı** — kalan 2.755 aday (DVIDS 2.168) + v2 modeliyle önerilen kutular (Grounding DINO yerine, çok daha isabetli) + havada/uzakta füze odaklı arama. Hedef: füze ve heli ≥10.000 kutu → eşitleme N'si ~%50 büyür.
4. **Kaynak çeşitliliği (İHA ve uçak)** — seraphim/kaggle payını sınıf başına en fazla ~%40'a indirmek; Anti-UAV, DUT Anti-UAV gibi gökyüzü-drone setleri, Commons uçak fotoğrafları.
5. **Model destekli etiket temizliği** — v2 modelini bütün havuzda çalıştırıp (a) etiketle çelişen, (b) kutusuz hedef bulunan, (c) yüksek kayıplı görüntüleri denetime göndermek. İnsan setlerindeki eksik kutuları da yakalar.
6. **Eğitim ayarları** — döndürme testinin sonucuna göre `degrees` ≈ 10; küçük hedef zayıfsa 1280 px veya P2 başlıklı model; çok ölçekli eğitim. Bunlar ancak v2 hata analizinden sonra seçilir.
7. **Çıkarım tarafı** — video için takip (ByteTrack) ve kareler arası doğrulama; uzak hedef için parçalı çıkarım (SAHI) seçeneği; telefona INT8 dışa aktarım.

## v2 bitince yapılacak hata analizi (v3'ü kesinleştirir)

- Sınıf başına ve boyuta göre (küçük/orta/büyük) mAP, karışıklık matrisi.
- test_ek'te uçak/İHA başarısı (kaynak dışı genelleme).
- Döndürme dayanıklılığı.
- En kötü 200 tahminin elle incelenmesi: yanlış alarm mı, kaçırma mı, kötü kutu mu, sınıf karışıklığı mı.
- Bu dağılım 1–6. maddelerin sırasını değiştirebilir.

## Şimdi (v2 eğitilirken, GPU gerektirmeyen) başlanabilecekler

- [ ] Arka plan görüntüsü toplama betiği ve ilk ~3.000 görüntü (Open Images kuş/uçurtma/balon/bulut).
- [ ] Saha çekim protokolü (kullanıcı için kısa talimat: mesafe, açı, süre, gece/gündüz).
- [ ] Kalan 2.755 adayın v2 modeliyle öneri almaya hazırlanması (model bitince çalışır).
- [ ] Gökyüzü-drone ve uçak setlerinin lisans/erişim taraması.

## Kullanıcı önerisi (06/10): kutu yerine çokgen (altıgen fikri) → YOLO11-seg

- Döndürmede kutunun büyüme sorunu (köşeleri dönen kutunun dış kutusu: kare 45°'de 2 kat, ince füze ~5–6 kat alan) çokgenle ortadan kalkar; Ultralytics maske varsa döndürülen noktalardan sıkı kutu hesaplar → `degrees` güvenle açılabilir.
- Sabit 6 köşe yerine serbest köşe: füze 4–6, uçak/heli 10–20 nokta.
- Elle çizim yerine: mevcut kutu → SAM (Segment Anything) maske → 8–20 noktalık çokgene sadeleştirme → denetim agent'ı yalnızca "maske doğru mu" bakar. SAM kutusu ile eski kutu çok farklıysa otomatik değiştirme yok, denetime gider.
- Model: YOLO11l-seg (çıkarım ~%10–20 yavaş; telefonda gerekirse yalnızca kutu çıkışı kullanılır). OBB (eğik dikdörtgen) uçak şekline uymadığı için ikinci seçenek.
- Kutu tutarlılığı ölçümü (tools/egitim/kutu_tutarlilik.py, v2 ep36 ile) hangi kaynaktan başlanacağını belirler.
