# Zaman çizelgesi

[← Ana sayfa](../README.md)

Bu repodaki commit'ler, her adımın gerçekleştiği zamana göre tarihlendi.

| Tarih | Adım | Sonuç |
|---|---|---|
| 01.10 | Proje planı ve kapsam dokümanı | Sınıflar, başarı ölçütleri, yol haritası |
| 03.10 | v1 veri toplama ve etiket denetim araçları | Hazır setlerden askeri uçak verisi, temas sayfaları |
| 04.10 sabah | v1 veri seti ve eğitim betiği | 6.910 eğitim / 757 doğrulama görüntüsü |
| 04.10 öğleden sonra | v1 eğitimi (yerel GPU, RTX 3050 Ti) | mAP50 0,775 · görüntü başına 3,8 ms |
| 04.10 akşam | v1 hata analizi | Füze 366 örnek; uçak sınıfları %20–22 karışıyor → v2 kararı |
| 04.10 gece | v2 birleşik havuz, yakın kopya ayıklama, otomatik kutu | 88.000+ görüntülük havuz |
| 05.10 sabah | Roboflow füze setleri, augment kopya eşleme | Benzersiz sayım şişmesi düzeltildi |
| 05.10 öğle | Grounding DINO kutu önerisi + çift kutu hatası düzeltmesi | Denetim yükü azaldı |
| 05.10 öğleden sonra | DVIDS ve Commons füze indiricileri | Gerçek fırlatma/uçuş füze görüntüleri |
| 05.10 boyunca | 6 tur iki aşamalı görsel denetim | Her sınıf ≥5.000 doğrulanmış görüntü |
| 05.10 gece | Kutu sayısına göre eşit seçim, sızıntı kontrolü | Sınıf başına 6.842 kutu |
| 06.10 gece | Colab'a parçalı yükleme, oturum dayanıklılığı | Eğitim 04:59'da başladı |
| 06.10 | İzleme paneli, kesinti yönetimi, etiket kutu tutarlılığı ölçümü | Sorunlu kaynaklar tespit edildi |
| 07.10 sabah | Elle kapanış aşaması, kesintisiz oturum geçişi | Öğrenme hızı kontrollü düşürüldü |
| 07.10 | Kaçırma analizi, dokümantasyon | Bu repo |
| 07–08.10 | 1280 px ince ayar (planlandı) | Küçük hedeflerde iyileşme hedefi |
