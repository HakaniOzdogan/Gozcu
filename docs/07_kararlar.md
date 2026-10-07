# Kararlar ve nedenleri

[← Ana sayfa](../README.md)

| Karar | Neden | Alternatif / bedeli |
|---|---|---|
| v1'i küçük ve hızlı tut | Önce hataların nerede olduğunu görmek | Düşük başarı bilerek kabul edildi |
| İki uçak sınıfını birleştir | v1'de %20–22 karışıklık; telefonla uzaktan bu ayrım güvenilir değil | Uçak tipi bilgisi kayboldu |
| Her sınıfta ≥5.000 doğrulanmış görüntü şartı | Füze 366 örnekle başarısızdı | Veri toplama günler sürdü |
| Kaynak etiketlerine körü körüne güvenmeme | Bazı setlerde "dizüstü bilgisayar = F-16" gibi hatalar | İki aşamalı denetim emeği |
| Yakın kopya ayıklama + sızıntı kontrolü | Şişirilmiş sayım ve şişirilmiş test sonucu riski | Ham sayı düştü |
| Sınıfları **kutu** sayısıyla eşitle | YOLO sınıf kaybı kutu başına hesaplanıyor | Uçak sınıfı daha az sahneyle eğitildi |
| Fazla veriyi ek test setine ayır | Eşitlemeden kalan veri israf olmasın; model kaynak dışı görüntüde ölçülsün | — |
| YOLO11l + 960 px | Küçük, uzak hedefler | Daha yavaş çıkarım; telefon için ayrıca küçük model gerekecek |
| Bulutta eğitim (Colab L4) | Yerel 4 GB GPU'da 6–11 gün sürecekti | Bulut kesintilerini yönetmek gerekti |
| Döndürme veri çoğaltması kapalı | Düz kutularda döndürme kutuyu büyütür | Eğik çekime dayanıklılık v3'e kaldı |
| Elle kapanış aşaması | Öğrenme hızı yüksekken minik kazançlar sayacı sıfırlıyordu | Eğitim ortasında kontrollü müdahale |
| Kesin karşılaştırmayı aynı test setine bırakma | Farklı setlerdeki sayılar yanıltıcı olur | Sonuç biraz geç kesinleşir |
