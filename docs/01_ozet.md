# Proje özeti

[← Ana sayfa](../README.md)

## Problem

Telefon kamerası gökyüzüne tutulduğunda görüntüdeki **uçak, helikopter, İHA (drone) ve füzeyi** bulup çerçeve içine alan bir model. Zorluk şurada: hedefler çoğu zaman görüntünün çok küçük bir parçası, gökyüzü ve bulutlar yanıltıcı, füze görüntüsü bulmak ise çok zor.

## Ne yaptım (7 günde, 1–7 Ekim 2026)

1. **Planlama:** Kapsamı, sınıfları ve başarı ölçütlerini yazılı hâle getirdim ([ilk proje dokümanı](ilk_proje_dokumani.pdf)).
2. **v1 – hızlı ilk model:** Hazır veri setlerinden 6.910 görüntüyle küçük bir model (YOLO11n) eğittim. Sonuç: mAP50 0,775.
3. **Hata analizi:** v1'in nerede yanıldığını ölçtüm. Sorun modelde değil verideydi: füze sınıfında yalnızca 366 örnek vardı; "savaş uçağı" ile "diğer uçak" birbirine %20–22 oranında karışıyordu.
4. **v2 – veri hattı:** 88.000+ görüntülük bir havuz topladım (ABD Savunma Bakanlığı arşivi DVIDS, Wikimedia Commons, Roboflow, Kaggle). Yakın kopyaları ayıkladım, otomatik kutu önerileri ürettim ve her görüntüyü **iki aşamalı görsel denetimden** geçirdim. Her sınıf için en az 5.000 doğrulanmış görüntü şartını koydum.
5. **v2 – eğitim:** Daha büyük bir modeli (YOLO11l) daha yüksek çözünürlükte (960 px) bulutta (Colab Pro, L4 GPU) eğittim; eğitimi kesintilere dayanıklı hâle getiren bir yönetim aracı yazdım.
6. **Ölçüm ve analiz:** Kaçırılan hedeflerin ne kadar "yakın" kaçtığını ve hangi veri kaynağının etiketlerinin gevşek olduğunu ölçtüm; v3 planını bu ölçümlere dayandırdım.

## Sonuç

v2, v1'e göre **hedef kaçırma oranını %31'den %14'e indirdi**; yanlış alarm oranı ~%9. Kaçırılan hedeflerin yaklaşık dörtte üçü "yakın kaçırma" (model hedefi görüyor ama emin olamıyor ya da türünü karıştırıyor); tamamen gözden kaçan oran %2,3. Ayrıntılar: [Sonuçlar](06_sonuclar.md).

## Öne çıkan mühendislik pratikleri

- **Veri odaklı yaklaşım:** Daha büyük model yerine önce veriyi düzelttim; v1'in hata analizi v2'nin bütün tasarımını belirledi.
- **Ölçmeden karar vermemek:** Sızıntı kontrolü (eğitim ve test setleri arasında aynı görüntünün kopyası olmaması), kaynak bazında etiket kalitesi ölçümü, kaçırma türleri analizi.
- **Dürüst değerlendirme:** Farklı ölçüm koşullarındaki sonuçları doğrudan karşılaştırmadım; bunu açıkça belirttim.
- **Kesintiye dayanıklı altyapı:** Bulut oturumu düşse, bilgisayar kapansa bile eğitim kaldığı yerden devam ediyor.

Sonraki adım: [v3 planı](10_v3.md).
