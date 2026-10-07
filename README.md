# Gözcü — Telefon Kamerasıyla Hava Hedefi Tespiti

Gökyüzündeki **uçak, helikopter, İHA ve füzeyi** telefon kamerasından gerçek zamanlı tespit etmek için geliştirilen bir YOLO tabanlı nesne tespit sistemi. Bu repo yalnızca modeli değil, **verinin nasıl toplandığını, nasıl temizlendiğini, hangi kararların neden alındığını ve yol boyunca çıkan sorunların nasıl çözüldüğünü** de belgeliyor.

![v1 ve v2 eğitim eğrileri](docs/gorseller/egitim_egrileri_v1_v2.png)

## Kısaca sonuçlar

| | v1 (04.10.2026) | v2 (07.10.2026, eğitim sürüyor) |
|---|---|---|
| Model | YOLO11n, 640 px | YOLO11l, 960 px |
| Sınıflar | 5 (savaş uçağı ayrı) | 4 (uçak, helikopter, İHA, füze) |
| Eğitim görüntüsü | 6.910 | 16.869 (sınıf başına eşit 6.842 kutu) |
| Füze örneği | 366 | ~5.860 görüntü |
| Duyarlılık (hedefi kaçırmama) | 0,685 | **0,857** |
| Kesinlik | 0,832 | **0,914** |
| mAP50 | 0,775 | **0,913** |
| mAP50-95 | 0,609 | **0,694** |

> v1 ve v2 farklı doğrulama setleriyle ölçüldü; v2'de iki uçak sınıfı birleşti. Kesin karşılaştırma, eğitim bitince aynı test setinde yapılacak ve bu tablo güncellenecek.

## Kimin için hangi sayfa?

| Okuyucu | Önerilen sayfa | Süre |
|---|---|---|
| İK / işe alım | [Proje özeti](docs/01_ozet.md) → [Sık sorulan sorular](docs/09_sss.md) | 5 dk |
| Teknik yönetici | [Zaman çizelgesi](docs/02_zaman_cizelgesi.md) → [Kararlar ve nedenleri](docs/07_kararlar.md) → [Sonuçlar](docs/06_sonuclar.md) | 15 dk |
| Mühendis | [v1](docs/03_v1.md) → [v2 veri hattı](docs/04_v2_veri_hatti.md) → [v2 eğitimi](docs/05_v2_egitim.md) → [Sorunlar ve çözümler](docs/08_sorunlar_cozumler.md) → [v3 planı](docs/10_v3.md) | 40 dk |

## Repo yapısı

```
docs/            süreci anlatan sayfalar, görseller, denetim kuralları
tools/veri/      veri toplama, yakın kopya ayıklama, otomatik kutu önerisi, görsel denetim, seçim
tools/egitim/    Colab eğitim yönetimi, kesintiye dayanıklı oturum geçişi, izleme ve analiz
degerlendirme/   v1 değerlendirme betiği ve panel
kuyruk/          uzun süren işlerin zincirleme betikleri
```

Veri setinin kendisi ve model ağırlıkları lisans ve boyut nedeniyle repoda yok; görselleri yalnızca kamu malı (DVIDS) kaynaklardan ve kendi ürettiğim grafiklerden kullandım.

**Teknolojiler:** Python · Ultralytics YOLO11 · PyTorch · Grounding DINO (Hugging Face) · OpenCV · imagehash · Google Colab Pro (L4 GPU) · Docker
