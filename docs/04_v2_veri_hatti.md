# v2 — veri hattı

[← Ana sayfa](../README.md)

v2'nin asıl işi veriydi. Hedef: her sınıfta **en az 5.000 benzersiz ve gözle doğrulanmış** görüntü.

![Eğitim setinden örnekler (DVIDS, kamu malı)](gorseller/ornek_veri_dvids.jpg)
*Eğitim setinden örnekler — renkler: mavi uçak, turuncu helikopter, yeşil İHA, kırmızı füze. Görüntüler ABD Savunma Bakanlığı arşivi DVIDS'ten (kamu malı).*

## 1. Kaynaklar

| Kaynak | Ne için | Not |
|---|---|---|
| DVIDS API (ABD Savunma Bakanlığı) | Gerçek fırlatma, uçuş, gemi üstü füze ve helikopter | Kamu malı |
| Wikimedia Commons | Müze, tören, test fotoğrafları | Atıf gerektiren lisanslar takip edildi |
| Roboflow Universe (13 set) | Füze ve askeri nesne setleri | Kendi etiketleri öneri olarak alındı, denetlendi |
| Kaggle askeri uçak seti, Seraphim drone seti, Open Images | Uçak, İHA, helikopter | İnsan etiketli setler |

İndiriciler **kaldığı yerden devam eder** ve **arka planda sıralı bir iş kuyruğunda** çalışır; hız sınırlarına (ör. Wikimedia) uyar. Python'un IPv6 bağlantısında istek başına ~170 sn takıldığı bulununca IPv4'e zorlandı.

## 2. Yakın kopya ayıklama

Aynı fotoğrafın farklı boyut, kırpma, ayna veya döndürülmüş kopyaları hem benzersiz sayımı şişirir hem eğitim–test sızıntısına yol açar.

- Her görüntü için **pHash ve dHash** parmak izi (90/180/270° döndürülmüş ve aynalanmış varyantlarıyla).
- Mesafesi eşiğin altında olanlar **union-find** ile aynı kümede toplanır; kümeden tek temsilci seçilir.
- Roboflow'un rastgele açılı döndürülmüş augment kopyaları parmak iziyle yakalanamadığı için **dosya adındaki orijinal görüntü kimliğinden** eşlendi. Bu düzeltme füzenin benzersiz sayısını 1.677'den 1.515'e indirdi; yani şişkinlik gerçekti.

## 3. Otomatik kutu önerisi (Grounding DINO)

Etiketsiz görüntüler için sıfır-atış (önceden bu sınıflar için eğitilmemiş) bir model olan **Grounding DINO** kutu önerdi. Bir hata yakalandı: model, kaynağın kendi kutusunun üstüne ikinci bir kutu ekliyordu (bir turda görüntülerin %47'sinde). Bunu, mevcut kutuyla IoU > 0,5 örtüşen önerileri atarak düzelttim ve etkilenen 2.948 görüntüyü temizleyip denetimi yeniden yaptım.

## 4. İki aşamalı görsel denetim

Öneriler doğrudan eğitime girmedi. Her görüntü iki aşamadan geçti:

1. **İlk göz:** 24'lük sayfalarda her görüntü kabul / red / kenara / döndür / kutu düzelt kararı alır.
2. **İkinci göz:** Kabul edilenler 16'lık büyük sayfalarda yeniden incelenir. Hatalı görülen her şey eğitimden çıkarılır.

| İlk göz sayfası (ham öneriler) | İkinci göz sayfası |
|---|---|
| ![](gorseller/denetim_1_goz.jpg) | ![](gorseller/denetim_2_goz.jpg) |

İlk göz sayfasında ham önerilerin neden denetim gerektirdiği görülüyor: gemiye "füze", yer aracına "helikopter", fırlatma dumanına "füze" kutusu.

Kurallar yazılıydı ve her turda çıkan yeni hata türüyle güncellendi: [denetim kuralları](kurallar/denetim_kurallari.md) · [doğrulama kuralları](kurallar/dogrulama_kurallari.md). Örnek kurallar:
- Görüntüdeki **bütün** hava hedefleri kutulu olmalı; biri kutusuzsa görüntü reddedilir (modelin "hedef yok" diye öğrenmemesi için).
- Füze kutusu yalnızca gövdeyi alır; alev ve duman hariç.
- Çizim, poster, maket, oyun ekranı, render → red.
- %80'den az emin olunan görüntü "kenara" alınır; sonra büyütülmüş sayfalarda yeniden bakılır.

İkinci gözün turlara göre hata oranı %8–43 arasında değişti; bu da ilk gözün tek başına yeterli olmadığını gösterdi.

## 5. Seçim ve sızıntı kontrolü

- **Kutu sayısına göre eşitleme:** YOLO'nun sınıf kaybı kutu başına hesaplandığı için sınıflar görüntü değil **kutu** sayısıyla eşitlendi: her sınıfta 6.842 kutu.
- **Bölme:** Eğitim 16.869 · doğrulama 2.094 · test 2.038 görüntü. Aynı yakın-kopya kümesinin üyeleri hiçbir zaman iki ayrı bölüme düşmez.
- **Ek test seti (~21.500 görüntü):** Eşitleme yüzünden eğitime giremeyen fazla uçak ve İHA görüntüleri yalnızca test için ayrıldı.
- **Sızıntı kontrolü:** Bütün bölümler arasında yeniden parmak izi karşılaştırması yapıldı. 1 kopya çifti ve 5 aşırı küçük kutu bulunup temizlendi.

Devamı: [v2 eğitimi](05_v2_egitim.md)
