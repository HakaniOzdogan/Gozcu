# Karşılaşılan sorunlar ve çözümler

[← Ana sayfa](../README.md)

| Sorun | Nasıl fark edildi | Çözüm |
|---|---|---|
| Roboflow augment kopyaları benzersiz sayımı şişiriyordu | Füze sayısı beklenenden hızlı artıyordu | Dosya adındaki orijinal kimlikle kardeş eşleme (`rf_orijinal.py`) |
| Grounding DINO mevcut kutunun üstüne ikinci kutu ekliyordu | Denetim sayfalarında çift kutular (%47) | IoU > 0,5 örtüşen önerileri atma + etkilenen görüntüleri temizleyip yeniden denetleme |
| İkinci göz başta gevşekti | Kaçan kutusuz hedef örneği | Sıkı kontrol listesi; o turun yeniden doğrulanması; sonradan hatalı bulunan görüntüyü eğitimden düşüren mantık |
| Önerisi olmayan görüntüler hiç aday sayılmıyordu | DVIDS'ten 13.331 görüntünün denetime gelmediği fark edildi | Aday tanımı düzeltildi |
| Python IPv6'da istek başına ~170 sn takılıyordu | curl 0,6 sn'de cevap alırken | IPv4'e zorlama |
| Bir turun uygulama adımı başka turun yarım kararlarını da uyguluyordu | Beklenmeyen kabul sayısı | 1.440 kayıt yedekten geri alındı; uygulama yalnızca kendi turunu işler |
| Colab ~50 MB üstü dosyayı yüklemiyordu, script boş oturum açma döngüsüne girdi | Gece 6 boş oturum | 45 MB'lık parçalı ve boyut doğrulamalı yükleme; hata olursa oturumu kapatıp dur |
| Yalnızca yükleme yapan oturum ~22 dk'da boşta sayılıp kapanıyordu | İki deneme aynı noktada koptu | Yükleme sırasında periyodik "dürtme" komutu |
| Bilgisayar kapanınca eğitim bağlantısı koptu | 4 epoch kaybı | Çalışan oturuma yeniden bağlanma; planlı aç/kapa düzeni |
| Bellek baskısı yerel Docker'ı kilitledi, script sağlıklı oturumu "düştü" sanıp kapatmaya çalıştı | Zaman aşımları | WSL bellek üst sınırı; kapatmadan önce oturumun sunucuda var olup olmadığını kontrol |
| Yeniden bağlanma kontrolü tek denemelikti, gereksiz oturum açtı | İki oturum riski | 3 deneme + oturum listede ise asla yeni oturum açmama |
| 24 saatlik oturum sınırı | Planlı | Yeni oturumu paralel hazırlayıp epoch sonunda ~2 dk kesintiyle geçiş (`oturum_gecis.py`) |

Genel ders: her kesinti bir sonraki için kalıcı bir koruma olarak koda girdi; aynı sorun ikinci kez yaşanmadı.
