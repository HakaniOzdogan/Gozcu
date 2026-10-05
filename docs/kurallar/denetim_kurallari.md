# Gözcü v2 denetim kuralları (denetim agent'ları için)

Amaç: hava savunma tespit modeli (YOLO) için etiket kalitesi. Sınıflar: **ucak** (savaş + yolcu/nakliye/bombardıman, bütün insanlı sabit kanatlı), **heli** (helikopter), **iha** (insansız hava aracı, drone), **fuze** (füze, roket; rampada, uçarken, uçak altında).

Komutlar (çalışma klasörü `D:\Users\Hakan\Desktop\Proje\Gozcu`, Python: `.venv-veri\Scripts\python.exe`, ortam değişkeni `DENETIM_AJAN=<senin no>` ŞART):
- `python tools/veri/denetim_v2.py sayfa <n>` → `data/havuz/denetim/v2/sayfa_<n>.jpg` (24 görüntü, numaralı 0-23, öneri kutuları renkli ve sınıf adlı)
- `python tools/veri/denetim_v2.py karar <n> [red no ...] [K<no> ...] [S<no>|T<no>|Y<no> ...] [<no>.<kutu>=<sinif|x> ...]` → sayfadaki listelenmeyen her görüntü KABUL
- `python tools/veri/denetim_v2.py durum`

Bir görüntü için karar:
- **KABUL** (hiçbir şey yazma): görüntüdeki bütün hedefler (ucak/heli/iha/fuze) kutulu VE her kutu doğru sınıfta, kutular nesneyi makul sarıyor.
- **RED** (numarayı yaz): eksik kutu (görünen bir hedef kutusuz), yanlış sınıf, hedef olmayan şeye kutu (gemi, insan, kara aracı, top, duman), bütün kareyi kaplayan anlamsız kutu, çizim/3B render/oyun/infografik/haber grafiği/kolaj, tamamen bulanık görüntü.
- **K<no> (kenara)**: emin değilsen (%80'in altında). Tahmin yürütme; şüphede kenara koy.
- **<no>.<kutu>=<sinif> (sınıf düzelterek kabul)**: kutu yerinde ama sınıfı yanlış. Kutu etiketi sayfada `sinif.kutuno` diye yazılı (ör. `ucak.1`). Örnek: görüntü 2'deki `ucak.0` aslında füzeyse `2.0=fuze`. Sınıflar: ucak, heli, iha, fuze.
- **<no>.<kutu>=x (kutu silerek kabul)**: hedef olmayan şeye konmuş kutu (insan, araç, el arabası, gemi, mermi/top mermisi, duman) → `1.1=x`. Diğer kutular doğru ve EKSİK hedef yoksa kabul olur. Bütün kutular silinecekse RED yaz.
- Düzeltmeden sonra bile görünen bir hedef kutusuz kalıyorsa → RED (kutu çizemeyiz).
- **S/T/Y<no> (döndürerek kabul)**: görüntü yan ya da ters ama kutular doğru: S=saat yönünde 90° düzeltilmeli, T=saatin tersine 90°, Y=180°. (Gökyüzü/zemin hangi yönde olmalı diye düşün.)

Sık hatalar (önerici Grounding DINO): kalkan/uçan füzeyi `ucak` sanar → `=fuze` ile düzelt; uçağın altındaki füze/bomba kutusuz kalabilir → görünür füze kutusuzsa RED; askeri kara aracına/insana kutu koyar → `=x`. Bomba, top mermisi, mühimmat arabası hedef DEĞİL. Tablo/resim/çizim (ör. gemi tablosu) → RED.
Dikkat: füzenin yanında uçak/helikopter varsa onun da kutusu olmalı (yoksa RED). Duman izinin tamamını değil füze gövdesini saran kutu doğrudur. Müzede sergilenen gerçek füze/uçak fotoğrafı geçerlidir.

Çalışma biçimi: sana verilen sayfa aralığını sırayla yap; her sayfa için önce `sayfa`, görüntüyü oku, hemen `karar`. Başka dosya okuma/yazma yok. Her sayfadan sonra kısa bir satır not tut (sayfa, kabul/red/kenar sayısı); sonunda yalnızca toplamları ve dikkat çeken sorunları (≤10 satır) raporla.

## Ek (yönetici kalibrasyonu, ilk parçadan sonra) — KENARA yalnızca gerçekten ne olduğunu anlayamadığın görüntüler içindir
- **Yön belirsiz**: görüntü yan/ters görünüyor ama kutular ve sınıflar doğruysa, yönden emin değilsen döndürmeden KABUL et (hiçbir şey yazma). Döndürmeyi yalnızca yön açıksa yaz: zemin/ağaç/duman tabanı SOLDA ise `T`, SAĞDA ise `S`, ÜSTTE ise `Y`.
- **Çift kutu** (aynı nesnede ucak+fuze, iha+fuze vb.): yanlış olanı `=x` ile sil, doğruyu bırak → KABUL. Kenara koyma.
- **Uzay/test roketi, silodaki, rampadaki, müzedeki füze** hedef nettir → `fuze` olarak KABUL (kutular doğruysa).
- Haber ekranı görüntüsü (yazı bandı/logo üstünde) → RED; kitap kapağı, kolaj → RED.
- Hedef çok küçük ama ne olduğu belli ve kutu doğru → KABUL.
- **V-22 Osprey (tiltrotor)** → `ucak`. Predator/Reaper/Global Hawk/TB2 → `iha`. Bomba (füze değil), fırlatıcı araç (HIMARS, THAAD rampası) hedef DEĞİL.
- Kutunun içinde hedefin kendisi açıkça GÖRÜNMÜYORSA (yalnızca duman izi, karenin kenarında boşluk) → K. Füze yakın planda uçağın kanadına/gövdesine takılıysa ve uçak kutusuzsa → RED.

## Döndürülmüş augment kareleri (köşeleri siyah, eğik görüntü) — 05/10 eklendi
- Siyah köşeli/eğik olması TEK BAŞINA red ya da K sebebi DEĞİL (kopyalar kodla ayıklanıyor; çoğu orijinalin tek kopyası).
- Normal kurallarla değerlendir: hedef görünüyor, kutu hedefi makul sarıyor (eğiklik yüzünden biraz bol olabilir) → kabul.
- Kutu hedefin yarısından fazlasını kaçırıyor ya da hedefin iki katından da bol → o kutu `=x`; doğru kutu kalmıyorsa RED.
- Siyah alanda/karanlık dokuda hedef seçilemiyorsa RED (hedefsiz).
- Onlarca üst üste kutulu uydu/havaalanı görüntüsü → RED.

## Ek kalibrasyon (05/10, tur 3)
- Aynı hedefe hâlâ iki üst üste kutu varsa: iyi sarani bırak, diğerini `=x`. Kutu numarasını okuyamıyorsan o görüntüyü K yap (çift kutulu kabul ETME).
- Hedef olmayan nesnedeki kutu (insan, araç, fırlatıcı, bomba, kuş) `=x`; hedef kalmazsa RED.
- Kadrajda görünür ama kutusuz hedef (ikinci füze, arka plandaki uçak/heli) → K.
- 3B render, çizim, kolaj, infografik, haber/TV ekranı, kitap/dergi sayfası, oyuncak/RC/maket, oyun ekranı, kokpit içi, onlarca üst üste kutulu uydu/havaalanı → RED.
- Uzay roketleri fuze; V-22 Osprey ucak; kuş hedef değil.
- K'yı yalnızca gerçek belirsizlikte kullan (%80'den az emin).
