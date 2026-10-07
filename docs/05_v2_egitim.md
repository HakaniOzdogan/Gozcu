# v2 — eğitim

[← Ana sayfa](../README.md)

| | |
|---|---|
| Model | YOLO11l (~25M parametre) |
| Çözünürlük | 960 px |
| Donanım | Google Colab Pro, NVIDIA L4 GPU |
| Veri çoğaltma | mozaik, ölçek ±%50, kaydırma, yatay ayna, renk doygunluğu/parlaklık; döndürme kapalı (bilinçli karar, aşağıda) |
| Erken durma | sabır 30 epoch + mozaiksiz kapanış aşaması |

## Eğitim yönetimi

Eğitimi yerel bilgisayardaki bir betik (`tools/egitim/colab_egit.py`) yönetir: oturum açar, veriyi yükler, eğitimi başlatır, her 5 dakikada durum sorar, her epoch'un kontrol noktasını yerele indirir; oturum düşerse yeni oturumda kaldığı yerden devam eder. Bu yapı, yol boyunca çıkan her sorunla birlikte sağlamlaştı (bkz. [Sorunlar ve çözümler](08_sorunlar_cozumler.md)).

![Eğitim eğrileri](gorseller/egitim_egrileri_v1_v2.png)

## Kapanış aşaması (öğrenme hızının kontrollü düşürülmesi)

90. epoch civarında model doyma noktasına yaklaştı ama minik iyileşmeler erken durma sayacını sürekli sıfırlıyordu; öğrenme hızı ise hâlâ başlangıcın ~%70'indeydi. Eğitimi beklemek yerine **elle kapanış** başlattım: 25 epoch boyunca öğrenme hızı yumuşakça en düşüğe iniyor, son 15 epoch mozaiksiz. Kapanış başladıktan sonraki 10 epoch'taki artış, önceki 10 epoch'unkinin ~3 katı oldu.

## Bilinçli olarak yapılmayanlar

- **Döndürme veri çoğaltması kapalı:** YOLO kutuları ekrana paralel olduğu için döndürülen görüntüde kutu, dönen nesnenin köşelerinden yeniden çizilir ve büyür (kare kutu 45°'de 2 kat alan). Bu, kutu hassasiyetini düşürür. Çözüm v3'te: çokgen etiket (segmentasyon) ile döndürme.
- **Eğitim ortasında ayar değiştirme yok:** Kapanış dışında çalışan eğitime dokunulmadı; değişiklikler bir sonraki sürüme bırakıldı.

## Sırada

- 1280 px'te ince ayar (küçük ve uzak hedefler için).
- Aynı test setinde v1–v2 karşılaştırması, sınıf ve boyut bazında sonuçlar, döndürme dayanıklılık testi, hız ölçümü.
