# Gözcü v2 — iş durumu (kaldığın yerden devam için)

Kesin şartlar (kullanıcı): 4 sınıf (ucak/helikopter/iha/fuze), her sınıfta ≥5.000 BENZERSİZ + gözle doğrulanmış görüntü olmadan v2 eğitimi YASAK. Eşit N. Eğitim: YOLO11l, 960 px, Colab Pro L4, üst sınır 300 epoch, sabır 30 → +10 epoch mozaik kapalı kapanış. Emin olunmayan (<%80) görüntü kenara (K). Limit: %90'da toparla, %97 dur (`node ~/.claude/limit-izleyici/limit.mjs`).

## Hat
1. İndirme: DVIDS tur1 ✓ (11.944), tur2 ⏳ (log `%USERPROFILE%\gozcu_indirme\dvids\tur2.log`); Roboflow tur1 ✓, tur2 ✓ (14.682); Seraphim ✓; Commons ⏳ (`tools/veri/commons_fuze.py indir`, log `%USERPROFILE%\gozcu_indirme\commons\indir.log`; kayit.csv'ye yalnızca sonda yazar)
2. Parmak izi: `tools/veri/yakin_kopya.py hash` (artımlı, döndürme varyantlı)
3. Benzersiz sayım: `tools/veri/benzersiz.py` → `data/havuz/kumeler_v2.csv`
4. Öneri: `tools/veri/oneri_gdino.py` (Grounding DINO, ARTIMLI: oneriler5/liste.csv'deki işlenmişleri atlar)
5. Denetim 1. göz: `tools/veri/denetim_v2.py sayfa/karar` (KURALLAR.md; `DENETIM_AJAN=n` → `kararlar_n.csv`; `DENETIM_TUR=2` → ayrı liste `sayfa_listesi_2.txt`, sayfalar `sayfa_2_NNNN.jpg`, karar verilmişler listede yok). 20 sayfalık Sonnet parçaları.
6. Denetim 2. göz: `dhepsini_ciz` sonra `dsayfa/dkarar` (DOGRULAMA.md; yalnızca kabuller, düzeltmeli, 16'lık büyük kareler; hatalı → `kararlar_z<ajan>.csv` kenara). 21 sayfalık Sonnet parçaları. 1. turda 1. göz kabullerinin ~%20'si hatalı çıktı → 2. göz ŞART.
7. Uygula: `denetim_v2.py uygula` (YALNIZCA yönetici; önce kayit.csv yedeği; ikinci kez çalışırsa doğrulanmışları atlar)
8. Kaggle'dan ucak/heli tamamlama (kuyrukta `kaggle_havuz`)
9. Yeniden: hash → benzersiz → her sınıf ≥5.000 mü? Değilse yeni kaynak (`data/havuz/denetim/v2/KAYNAK_RAPORU.md`)
10. Kenara füzeler en sonda büyütülerek yeniden incelenir (yalnızca emin olunanlar).
11. Seçim: `secim.py --esit --cikis data\gozcu_v2` → `veri_kontrol.py` → `tools/egitim/colab_egit.py --ad gozcu_v2_l960 --veri data\gozcu_v2 --model yolo11l.pt`

## Son durum (2026-10-05 04:15)
Benzersiz doğrulanmış: ucak 4.376 · heli 3.585 · iha 17.063 · fuze 1.689. Eksik: ucak 624, heli 1.415, fuze 3.311.
1. tur bitti: 3.908 aday → kabul 2.172, red 823, kenara 913. Uygulandı (yedek: kayit_yedek_uygula_v2.csv).
Çalışıyor (log `data/havuz/zincir_tur2.log`): kayit_birlestir (Roboflow tur2) → hash → benzersiz → oneri_gdino (yalnızca yeni adaylar).
SONRA: `DENETIM_TUR=2 denetim_v2.py hepsini_ciz` → 1. göz agent'ları → `DENETIM_TUR=2 dhepsini_ciz` → 2. göz → uygula → benzersiz.

## İş kuyruğu (limit %90'da sistem boş kalmasın)
`python tools/is_kuyrugu.py durum|ekle|calistir` — makine işleri sırayla (log: kuyruk/). Sırada: hash_tur2 (DVIDS tur2 bitince), kaggle_havuz (DVIDS tur2 + Commons bitince), kayit_birlestir (artık boş geçer; elle çalıştırıldı).

## 05/10 04:20 — BELLEK BASKISI (06:10 kullanıcı onayıyla yeniden başlatıldı; artık boş RAM >4 GB ise sırayla kendin başlat)
Kapananlar: Commons indir (yeniden çalışınca kaldığı yerden sürer; inen dosyaları kayda geri ekler), DVIDS tur2 (tara+indir), kuyruk yürütücüsü (artık açılışta yarım işleri yeniden sıraya alır), zincir_tur2'nin GDINO adımı.
Tamamlanmış olanlar: kayit_birlestir (Roboflow tur2 eklendi), hash (75.893), benzersiz (tohum kutuları artık aday sayılıyor).
Güncel: doğrulanmış ucak 4.372 · heli 3.583 · iha 17.051 · fuze 1.677; denetlenecek benzersiz aday 5.622 (fuze yeni aday 3.206).
Onay gelince: oneri_gdino.py (artımlı) → DENETIM_TUR=2 hepsini_ciz → 1. göz → 2. göz → uygula. Ayrıca Commons, DVIDS tur2, kuyruk yürütücüsü.
06:12: GDINO (yeni 3.482 aday, log oneri6.log) çalışıyor; bittiğinde otomatik: Commons + DVIDS tur2 (PARALEL=2) + kuyruk yürütücüsü. Sonra: DENETIM_TUR=2 hepsini_ciz → 1. göz → 2. göz.
06:50: GDINO bitti (7.390/9.533 öneri). Tur-2 sayfaları çizildi: sayfa_2_0000..0145 (3.481 aday). 1. göz agent'ları: 21 (0-19), 22 (20-39) çalışıyor; sıradaki 23 (40-59), 24 (60-79), 25 (80-99), 26 (100-119), 27 (120-139), 28 (140-145). Commons + DVIDS tur2 + kuyruk 06:43'te yeniden başladı.

## 05/10 06:58 — limit %90, durdum (yenilenme 08:50; 08:52'de otomatik uyanma)
Tur-2 1. göz bitti: sayfa 0-19 (ajan 21), 20-39 (22), 40-59 (23), 60-79 (24).
SORUN: rf_milbase siyah köşeli döndürülmüş augment kareler tutarsız: ajan 24 %76 RED, 22/23 ~%1 RED (23 sayfa 45'te çift/bol kutuluları kabul etmiş → 2. göz yakalamalı).
ÇÖZÜM yapıldı: tools/veri/rf_orijinal.py → data/havuz/rf_orijinal.csv (Roboflow zip adlarından 15.305 dosya → 5.838 orijinal). benzersiz.py ve secim.py aynı orijinali tek kümeye bağlıyor. Yeni sayım: doğrulanmış ucak 4.367 · heli 3.582 · iha 17.048 · fuze 1.515 (eski 1.677 augment kopyalarıyla şişmişti). Eksik: ucak 633, heli 1.418, fuze 3.485. (yedek kumeler_v2_yedek_once_rforj.csv)
KURALLAR.md + DOGRULAMA.md'ye "döndürülmüş augment" kuralı eklendi (tek başına red/K değil; kutuya bak).
SIRADA (yenilenince, en fazla 2 agent): ajan 29 → sayfa 60-79 yeniden (24'ü ezer, yeni kural); ajan 25 → 80-99; 26 → 100-119; 27 → 120-139; 28 → 140-145. Sonra DENETIM_TUR=2 dhepsini_ciz → 2. göz (21'lik parçalar) → yedek + DENETIM_TUR=2 uygula → benzersiz. Ardından kenara görüntüleri büyük boyutla yeniden inceleme.
Agent istemi: KURALLAR.md'yi oku; `DENETIM_TUR=2 DENETIM_AJAN=<n> ... denetim_v2.py karar <sayfa> [arg]`; ek kalibrasyon (çift kutu → kötüsünü =x; hedefsiz → RED; K yalnızca anlaşılmayan).

## 05/10 07:25 — kullanıcı isteğiyle makine işleri (Claude'suz)
- Roboflow 3. tur (log %USERPROFILE%\gozcu_indirme\roboflow\tur3.log): rf_ncmulti, rf_nmissile, rf_msubset, rf_milobj, rf_muhimmat, rf_floren → satırlar data/havuz/kayit_bekleyen/ (kayit.csv'ye kayit_birlestir.py ile eklenir; kuyrukta var). Bitince rf_orijinal.py otomatik yeniden çalışır.
- Yedek: robocopy proje → %USERPROFILE%\gozcu_yedek\Gozcu (düşük öncelik, log %USERPROFILE%\gozcu_yedek\yedek.log; .venv hariç).
- secim.py KAYNAK_ONCELIK'te olmayan kaynaklar (rf_*, dvids) KeyError veriyordu → .get(.., 9) ile düzeltildi.
- Tur-3 sonrası sıra: kayit_birlestir → yakin_kopya.py hash → benzersiz → oneri_gdino (artımlı) → DENETIM_TUR=3 denetim.

## 05/10 ~09:40 — tur 2 UYGULANDI
1. göz: ajan 21-27 + 29 (60-79 yeniden). 2. göz: z30-z35, 129 sayfa, ~%34 hatalı → kenara. uygula: kabul 1430 (yedek kayit_yedek_uygula_tur2.csv).
Roboflow 3. tur kayda eklendi (12.085; yedek kayit_yedek_rf_tur3_oncesi.csv), hash bitti.
GÜNCEL benzersiz doğrulanmış: ucak 4.424 · heli 3.546 · iha 16.872 · fuze 2.819. Eksik: ucak 576, heli 1.454, fuze 2.181.
Yeni aday: ucak 1.691 · heli 3.523 · iha 385 · fuze 3.191 (8.436 aday; rf_floren 1.919, rf_ncmulti 1.615, rf_msubset 1.251, dvids 2.141...).
Çalışıyor: oneri_gdino (log data/havuz/oneri7.log). SONRA: DENETIM_TUR=3 hepsini_ciz → 1. göz (ajan 41+) → DENETIM_TUR=3 dhepsini_ciz → 2. göz (z50+) → yedek + DENETIM_TUR=3 uygula → benzersiz.
Kenara havuzu tur sonunda büyük boyutla yeniden incelenecek (özellikle füze).
05/10 ~10:00 BELLEK BASKISI (2.): GDINO ve zincir kapandı; GDINO ayrık süreç olarak yeniden başladı (log oneri7.log). Kuyruk yürütücüsü + DVIDS indir: kuyruk/yeniden_baslat.sh bekliyor (GDINO bitti + RAM>4GB + tara bitti). Commons ve DVIDS tara ayakta.
10:45: GDINO bitti (13.686/15.829). Tur-3 sayfaları: sayfa_3_0000..0262 (6.295 aday). 1. göz: ajan 41 (0-19), 42 (20-39) çalışıyor; sıradakiler 43 (40-59) ... 54 (260-262 dahil son parça 240-262). 2. göz ajanları z60+.
11:00 HATA BULUNDU+DÜZELTİLDİ: tohumlu (Roboflow) görüntülerde GDINO aynı nesneye 2. kutu ekliyordu (tur 3'te 2.948 görüntü, 4.052 kutu). oneri_gdino.py düzeltildi; tools/veri/cift_kutu_temizle.py ile tur-3 önerileri temizlendi (yedek data/havuz/yedek_oneriler5_tur3/). Eski 0-39 kararları iptal/ klasörüne alındı, sayfalar yeniden çizildi, 41/42 yeniden çalışıyor. Ek kalibrasyon KURALLAR.md sonunda.
NOT: tur-2'de 2. gözün "çift kutu" diye kenara attıkları da bu hatadan; kenara incelemesinde cift_kutu_temizle ile düzeltilip yeniden bakılmalı.
Kullanıcı 05/10: limitin %100'ünü kullan (%90'da durma).
11:05: tur-3 1. göz biten: 0-99 (ajan 41-45). Çalışan: 46 (100-119), 47 (120-139). Limit %89; dolarsa 13:52 cron uyanması var. Kalan: 140-262 (ajan 48+). 96-99 (rf_milobj) fırlatıcı kutuları sıkı RED edildi — kenara incelemesinde bakılabilir.
11:10: tur-3 1. göz biten 0-139 (ajan 41-47). Çalışan 48 (140-159). Limit %95. Yarıda kesilirse: DENETIM_TUR=3 durum → ilk kararsız sayfadan devam. Kalan 160-262 (ajan 49-54). 13:52 cron uyanması kurulu.
14:05: tur-3 1. göz BİTTİ (kabul 3.891, red 1.467, kenara 938). 2. göz sayfaları dogrula_3_0000..0243 (21'lik parçalar: z60 0-20, z61 21-41, z62 42-62, z63 63-83, z64 84-104, z65 105-125, z66 126-146, z67 147-167, z68 168-188, z69 189-209, z70 210-230, z71 231-243). z60/z61 çalışıyor. Haftalık %90.
14:15: z60 (0-20) 21/336, z61 (21-41) 20/336 hatalı — fazla gevşek (dogrula_3_0028 #15'te kutusuz 3. heli kaçmış). z62+ sıkı kontrol listesiyle; sonunda 0-41 sıkı listeyle yeniden doğrulanacak (z72: 0-20, z73: 21-41).
14:35: 3. tur uygulandı + 0-41 yeniden doğrulandı (z72/z73). Güncel: ucak 4.825, heli 5.369 ✓, iha 16.964 ✓, fuze 3.951. Kenara kurtarma hazır: 397 çift kutulu kenara görüntü temizlendi (yedek yedek_oneriler5_kenara/), DENETIM_TUR=K1 sayfaları çizildi (sayfa_K1_*). K1 ajan adları: 1. göz DENETIM_AJAN=zk81 (z dosyalarından sonra sıralansın), 2. göz zk91. Kullanıcıya soruldu: 4. tur mu, eşik ~3.950 mü?
~15:00: K1 kenara kurtarma uygulandı (kabul 143). Güncel: ucak 4.842 (-158), heli 5.369 ✓, iha 16.964 ✓, fuze 3.986 (-1.014). HATA DÜZELTİLDİ: Python urllib IPv6'da ~170 sn takılıyordu → dvids_fuze.py ve commons_fuze.py IPv4'e zorlandı, DVIDS PARALEL=4; ikisi ayrık süreç olarak yeniden başladı (DVIDS 15.481 görsel). Sıradaki (9 Ekim haftalık yenilenince, cron 04:03): DVIDS bitince kayit kontrol → yakin_kopya hash → benzersiz → oneri_gdino (ayrık süreç) → DENETIM_TUR=4 (füze ağırlıklı) → uygula → her sınıf ≥5.000 → secim --esit → veri_kontrol → colab_egit.
Tur-4 hazırlık zinciri: kuyruk/tur4_hazirla.sh (log kuyruk/tur4_hazirla.log) — DVIDS bitince benzersiz → GDINO (oneri8.log) → DENETIM_TUR=4 hepsini_ciz kendiliğinden.
16:45: HATA: öneri dosyası olmayan etiketsiz görüntüler aday sayılmıyordu → GDINO hiç bakmıyordu (DVIDS 13.331 görüntü kenarda kalmış). benzersiz.py düzeltildi (GDINO'nun görmediği etiketsizler aday). GDINO başladı (oneri9.log). Bitince: DENETIM_TUR=5 hepsini_ciz → 1./2. göz. Tur 4 1. göz: ajan 81 (0-22), 82 (23-45) çalışıyor. Commons bitince de benzersiz → GDINO → tur 6 (veya 5'e eklenmeden ayrı).
17:05: limit sıfırlandı (haftalık %1). Tur 4: 1. göz 81/82, 2. göz 90 → uygulandı (kabul 87). K2 = kenara füze son incelemesi (büyük kareler, DENETIM_BUYUK=1): 2.532 benzersiz kenara füze, 159 sayfa (sayfa_K2_*). 1. göz ajanları zk82 (0-19), zk83 (20-39), zk84 (40-59) çalışıyor; sıradaki zk85 60-79, zk86 80-99, zk87 100-119, zk88 120-139, zk89 140-158. 2. göz ajanları zk9x (kararlar_zzk9x en sona sıralanır). GDINO (oneri9.log) 11.196 DVIDS adayında çalışıyor → bitince DENETIM_TUR=5.
~17:00: K2 uygulandı (kabul 116; 2. göz 280/360 hatalı buldu). GDINO oneri9 750/11196 (yavaş, VRAM dolu). Bitince: benzersiz → DENETIM_TUR=5 hepsini_ciz → 1. göz (ajan 101+) → 2. göz (z11x) → uygula.
19:22: Commons (+7.434), DVIDS GDINO (16.206/28.116 önerili), Kaggle (hash 108.578) BİTTİ. kuyruk/tur5_hazirla.sh: benzersiz → TUR=5 sayfaları → GDINO Commons (oneri10.log) → benzersiz. Saatlik cron (XX:17) hattı ilerletiyor; 21:32 tur-5 agent'ları.
21:40: limit yenilendi. Benzersiz: ucak 14.143 ✓ heli 5.487 ✓ iha 16.846 ✓ fuze 4.075 (-925). Tur 5 (1.408 aday, 59 sayfa) 1. göz: ajan 101 (0-19), 102 (20-39), 103 (40-58) çalışıyor. Tur 6 (Commons ağırlıklı, 3.306 aday, 138 sayfa: sayfa_6_0000..0137; liste tur-5'le çakışmasın diye elle kuruldu) hazır → 1. göz ajan 111+ (20'lik parçalar), 2. göz z12x. Tur 5 2. göz z11x.

## 05/10 ~21:55
- Tur 5 uygulandı (2. göz z110/z114/z115 tamam). benzersiz_tur5.log çalışıyor.
- HATA+DÜZELTME: uygula bütün kararlar*.csv'yi okuyordu → tur-6 1. göz kararları (111-113) erken uygulandı; 1.440 kayıt yedekten geri alındı (kayit_hatali_tur6_uygulanmis.csv saklandı), tur6'da döndürme yoktu. uygula artık yalnızca DENETIM_TUR listesindeki dosyaları uyguluyor.
- Tur 6 1. göz: 0-59 bitti (111,112,113); 60-79 ajan 116, 80-99 ajan 117, 100-119 ajan 118 çalışıyor; 120-137 ajan 119 sırada.
- ~22:10 Tur 6 1. göz bitti (kabul 1613, red 1110, kenara 583). dogrula_6_0000..0100 çizildi. 2. göz: 0-16 z120, 17-33 z121, 34-50 z122 çalışıyor; sırada 51-67 z123, 68-84 z124, 85-100 z125. Sonra yedek → DENETIM_TUR=6 uygula → benzersiz.
- ~22:30 Tur 6 2. göz bitti (z120-z125), uygulandı; benzersiz_tur6.log çalışıyor.
- ~23:00 6. tur benzersiz: ucak 14420, heli 5603, iha 16858, fuze 5723 → HEPSİ ≥5000. secim --esit --artan_test → data/gozcu_v2 (N=5636), kopyalama sürüyor (secim_v2.log). Sonra veri_kontrol → colab_egit --model yolo11l.pt.
- 22:45 Kutu-eşit seçim (--esit_kutu, 6842 kutu/sınıf) kopyalanıyor. kuyruk/egitim_baslat.sh ayrık: secim → veri_kontrol → temizse colab_egit (egitim_v2.log, egitim_zinciri.log). Limit %96.
- 23:20 1. kontrol: 1 sızıntı + 5 küçük kutu (test_ek). kuyruk/egitim_baslat2.sh ayrık: düzelt → yeniden kontrol → temizse colab_egit.
- 06/10 02:45 Colab upload >50MB 500 hatası → colab_egit parçalı yükleme (45MB) + doğrulama + hata olursa dur. 6 boş oturum ~35 dk yandı (kapatıldı). Eğitim yeniden başlatıldı (egitim_v2.log).
- 03:40 p0042'de uzak klasör kayboldu → tur bazlı eksik parça yeniden yükleme eklendi, yeniden başlatıldı.
- 04:40 oturum 2 kez ~22 dk'da (yalnız upload, kernel boşta) kapandı → her 6 parçada exec dürtme eklendi, yeniden başlatıldı.
- 05:35 EĞİTİM ÇALIŞIYOR (oturum 10, 04:59 başladı), epoch ~10,5 dk.
- 06/10 ~07:20 Kullanıcı kararı: v2 eğitimi döndürmesiz (degrees 0) sürsün. BİTİNCE: döndürülmüş/eğik görüntülerle (ör. test + test_ek'ten ±10-30° döndürülmüş kopyalar) dayanıklılık testi yap; zayıfsa sonraki eğitimde degrees≈10 aç.
- 06/10 09:10 Bilgisayar 08:04'te kapatıldı → yerel denetleyici öldü, Colab oturumu 10 da kapandı (sunucuda oturum yok). Epoch 13 last.pt yerelde. colab_egit'e 'çalışan oturuma yeniden bağlan' eklendi. Kullanıcı birkaç saat sonra açacak: açınca colab_egit'i yeniden başlat (yeni oturum, last.pt epoch 13'ten devam). Eğitim bilgisayar AÇIK + uyumuyor + internet varken sürer.
- 06/10 12:35 Kullanıcı 'devam' → eğitim yeniden başlatıldı (epoch 13'ten).
- 06/10 12:45 Kullanıcı: bilgisayar eğitim bitene kadar KAPANMAYACAK. Bitince: best.pt doğrula, oturumu kapat, değerlendirme (v1-v2 aynı test, test_ek, döndürme testi, hız) yap.
- 06/10 19:45 Yerel Docker kilitlendi (ölçüm işi + Opera ~4GB bellek baskısı), script oturum 11'i 'düşmüş' sanıp kapatmaya çalıştı ama Docker kilitli olduğu için kapanmadı; eğitim Colab'da sürdü. Opera/WhatsApp/Logi kapatıldı (kullanıcı onayı), Docker yeniden başlatıldı, colab_durum oturum=11 yapılıp yeniden bağlanıldı (ep 41). colab_egit: 3 zaman aşımında kapatmadan önce 'sessions' ile oturum varlığı kontrolü eklendi (bir sonraki yeniden başlatmada devreye girer).
- 07/10 07:00 Elle kapanış: oturum 11'de ep91 sonunda eğitim durdurulup devam.pt + /content/KAPANIS_SIMDI='25 15' ile yeniden başlatıldı (colab_isci.py kapanis() bayrak kontrolü). Beklenen bitiş ~ep117, ~13:00. Yerel script yanlışlıkla oturum 12 açtı → kapatıldı; yeniden bağlanma 3 denemeli + oturum listede ise yeni oturum açmama koruması eklendi. KONTROL: /content/egitim.log'da 'KAPANIS (elle)' satırı.
- 07/10 07:15 Kullanıcı: Colab bakiye 63,68 CU, gerçek oran ~1,54 CU/saat (panel düzeltildi).
- 07/10 09:45 oturum 11→13 geçişi başladı (tools/egitim/oturum_gecis.py, kuyruk/oturum_gecis.sh). Kullanıcı: CU önemsiz, en kaliteli model, +24 saat olur → kuyruk/ince_ayar_1280.sh bekliyor: v2 BİTTİ → best.pt'den 1280 px, 30 ep, SGD lr0 .003 cos, mozaik yok → runs/gozcu_v2_l1280_ft, log data/havuz/egitim_ft.log. colab_egit'e --ek ve --baslangic eklendi.
- 07/10 12:45 Kullanıcı: bütçe önemsiz, v3 değil v2'yi zorla → YOLO11x 960 150ep cos paralel oturumda (kuyruk/x960.sh, runs/gozcu_v2_x960, data/havuz/egitim_x.log). 1280 FT zinciri de bekliyor.
- 07/10 15:15 Kullanıcı: 11x şimdilik 2. plan → durduruldu (last.pt ep4 yerelde, colab_durum oturum 1; devam için kuyruk/x960.sh). Öncelik: bilgisayarda v2 demosu + telefonda v1 .apk. 1280 FT sürüyor.
- 07/10 16:35 v2 TensorRT FP16 (mobil/modeller/gozcu_v2_l960.engine): 26,9 ms/~37 FPS (PyTorch 65 ms). Demo: tools/algi/demo.py (varsayılan engine). v1 telefon apk: Masaüstü/Gozcu_v0.1_v1model.apk (arm64, 25 MB). 1280 FT 16:29'da başladı (oturum 3).

## 07/10 19:55 — 1280 ince ayar durduruldu (kullanıcı kararı)
- 5 epoch, en iyi mAP50-95 0,589 (ep2) < v2_l960 0,696. Sebep: kutuların %20,7'si uzun kenarın %80'inden büyük; 1280'de DFL erimi (15×32=480 px) aşılıyor → büyük hedefler kutulanamıyor. 960'ta sorun yok.
- Ders: imgsz büyütmeden önce büyük kutu oranına bak. Küçük/uzak hedef için çözüm: 960 + hedef çevresi kırpıp yakınlaştırma.
- Colab oturumu kapatıldı, açık oturum yok. Kalan CU tahmini ~40. Ana model: v2_l960 (TensorRT motoru hazır).

## 07/10 — v2 değerlendirme paneline ekleniyor
- degerlendir.py v2 raporu (raporlar/v2, log degerlendirme/v2_rapor.log/.err) çalışıyor. Düzeltme: runs/<ad>/best.pt düzeninde results.csv artık bulunuyor.
- panel.html: kamera görüntüsü aynalı gösteriliyor (kutular da aynalanıyor; modele giden kare değişmiyor).
- panel: "Büyüt" (sayfa içi büyük görünüm), sağda iz kaydı (ByteTrack kimlikleriyle farklı cisim sayımı; /api/tahmin &iz=1&sifirla=1), "Avcı modu" (hedef izleme konsolu: güven/IoU/sınıf filtresi/öncelik/oto kilit/kilit ve kayıp süreleri/ayna/nişangâh/HUD rengi; hedef listesi + olay kaydı; ayarlar localStorage 'gozcu_avci'). Playwright + sahte kamerayla (y4m) denendi, JS hatası yok.
- Panel artık arka planda gizli çalışıyor (Python312, log degerlendirme/panel.log/.err); panel.py değişince süreci yeniden başlat.

## 07/10 22:15 — bilgisayar kapanıyor, durum kaydı
- Colab: açık oturum YOK, eğitim yok (1280 ince ayar durduruldu, 11x 2. planda). Kalan CU tahmini ~40.
- v2 test raporu (degerlendirme/raporlar/v2): yarıda durduruldu (sağlamlık 4/10'da, RAM 0,5 GB yüzünden çok yavaştı).
  rapor.json şu an GEÇİCİ (doğrulama seti değerleri; başka bir oturum yazdı). Yeniden çalıştır (panel.py kapalıyken ~20 dk):
    .venv-veri\Scripts\python.exe degerlendirme\degerlendir.py runs\gozcu_v2_l960\best.pt --ad v2 --imgsz 960 --veri data\gozcu_v2 --batch 4 --aciklama "YOLO11l, 960 px, 117 epoch, Colab L4"
- degerlendir.py: model.val(workers=2) eklendi (RAM).
- Telefon: Gozcu_v1.0.apk (OneDrive + Masaüstü) — v1/v2·640/v2·960 seçimi, otomatik etiket + sayım, logo, sürüm adı. Kullanıcıdan FPS/ms geri bildirimi bekleniyor → telefon modeli (11s/11m 640) seçimi.
- Bilgisayar demo: Masaüstü "Gozcu v2 Bilgisayar.bat" (TensorRT, ~35 FPS).
- GozcuMobil: logo_kaynak.jpeg, mipmap simgeleri, versionName 1.0 / versionCode 2.
