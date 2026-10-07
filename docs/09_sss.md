# Sık sorulan sorular

[← Ana sayfa](../README.md)

**Bu proje ne işe yarıyor?**
Telefon kamerası gökyüzüne tutulduğunda uçak, helikopter, İHA ve füzeyi tespit edip çerçeve içine alıyor.

**Tek başına mı yaptın?**
Evet, kişisel proje. Geliştirmede yapay zekâ destekli kodlama aracı (Claude Code) kullandım. Görsel denetimin ilk ve ikinci aşaması da yapay zekâ ajanlarıyla yürütüldü. Hedefleri, kabul kurallarını, sınıf tanımlarını ve önemli kararları ben belirledim. Sonuçları ölçerek doğruladım.

**En zor kısım neydi?**
Veri. Özellikle füze görüntüsü bulmak ve etiketlerin gerçekten doğru olduğundan emin olmak. Modeli eğitmek işin küçük kısmıydı.

**Neye dikkat ettin?**
- Modelin kendi kendini kandırmamasına: aynı görüntünün kopyasının hem eğitimde hem testte olmaması (sızıntı kontrolü).
- Sonuçları olduğundan iyi göstermemeye: farklı koşullardaki sayıları doğrudan karşılaştırmadım.
- Kararları ölçüme dayandırmaya: hata analizi, kaynak bazında etiket kalitesi, kaçırma türleri.

**Sonuç ne kadar iyi?**
v2, gördüğü 100 hedeften ~86'sını yakalıyor (v1: ~69); verdiği alarmların ~%91'i doğru. Ayrıntılar: [Sonuçlar](06_sonuclar.md).

**Hangi teknolojileri kullandın?**
Python, Ultralytics YOLO11, PyTorch, Grounding DINO, OpenCV, imagehash, Google Colab Pro (L4 GPU), Docker.

**Ne kadar sürdü?**
İlk plandan v2 eğitimine kadar 7 gün (1–7 Ekim 2026). Bkz. [Zaman çizelgesi](02_zaman_cizelgesi.md).

**Bir sonraki adım ne?**
Telefona uygun küçük model, video takibi ve çokgen etiketlerle v3. Bkz. [v3 planı](10_v3.md).
