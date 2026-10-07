# Sonuçlar ve ölçümler

[← Ana sayfa](../README.md)

> Eğitim sürüyor; değerler 07.10.2026 öğle itibarıyladır ve eğitim bitince güncellenecek.

## v1 ve v2

| | Kesinlik | Duyarlılık | mAP50 | mAP50-95 |
|---|---|---|---|---|
| v1 (YOLO11n 640) | 0,832 | 0,685 | 0,775 | 0,609 |
| v2 (YOLO11l 960) | **0,914** | **0,857** | **0,913** | **0,694** |

Günlük dille: v2, gördüğü 100 hedeften ~86'sını yakalıyor (v1: ~69); verdiği her 100 alarmdan ~91'i gerçek hedef.

**Dürüstlük notu:** İki model farklı doğrulama setleriyle ölçüldü ve v2'de iki uçak sınıfı birleşti; farkın bir kısmı sınavın değişmesinden geliyor. Bu yüzden kesin karşılaştırma aynı test setinde yapılacak.

## Kaçan hedefler ne kadar kaçtı?

Doğrulama setindeki 2.735 hedefin her biri için modelin en yakın tahminine bakıldı (güven eşiği 0,25):

![Kaçırma analizi](gorseller/kacirma_analizi.png)

| Durum | Oran | Anlamı |
|---|---|---|
| Yakalandı | %89,1 | |
| Düşük güven | %5,2 | Doğru yer, doğru sınıf; model emin olamadı |
| Kötü kutu | %2,0 | Yer yakın, kutu kaymış |
| Yanlış sınıf | %1,4 | Yer doğru, tür yanlış |
| Hiç görmedi | %2,3 | Gerçek kaçırma |

Kaçırmaların yaklaşık **dörtte üçü "yakın kaçırma"**. En zor grup küçük hedefler (helikopterde %8,8 tamamen gözden kaçma) ve orta boy füzeler (%11 düşük güven). Bu, sınıfa özel güven eşikleri ve video takibiyle büyük ölçüde toparlanabilir.

## Etiket kalitesi: hangi kaynak sorunlu?

Eğitim sırasındaki model, eğitim setindeki her etiket kutusuyla karşılaştırıldı (modelin emin olduğu ama etiketle yalnızca orta düzeyde örtüştüğü kutular "gevşek etiket" adayıdır):

| Kaynak | Sınıf | Gevşek kutu |
|---|---|---|
| Kaggle, DVIDS, Commons | uçak, helikopter, füze | %3–11 (iyi) |
| Seraphim | İHA | %23 |
| Roboflow füze setleri (5 set) | füze | **%30–45** |

Sonuç: kutu hassasiyeti sorunu her yere yayılmış değil; birkaç kaynakta toplanmış. v3'teki etiket temizliği bu kaynaklardan başlayacak.
