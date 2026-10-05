# İkinci göz: doğrulama (yalnızca HATA ara)

Her doğrulama sayfasında 16 görüntü var (numara 0-15). Hepsi ilk denetimde KABUL edildi; kutular düzeltilmiş son hâlleriyle çizili.
Görevin, eğitime girmesi yanlış olacak görüntüleri bulmak. Şüphe varsa HATALI say: hatalı işaretlenen görüntü silinmez, kenara gider.

Sınıflar:
- **ucak**: insanlı sabit kanatlı uçak, V-22 dahil.
- **heli**: helikopter.
- **iha**: insansız hava aracı. Predator, Reaper, TB2 ve hedef dronları dahil.
- **fuze**: füze ya da roket; uçarken, rampada, müzede veya taşınırken.

Bir görüntüyü HATALI say:
1. Görünür bir hedef kutusuzsa. Örnekler: arabada ya da elde taşınan füze, helikopterin ateşlediği roket, kutulu füzenin yanında kutusuz helikopter veya uçak. Kadrajda kısmen görünen ama tanınan uçak gövdesi ya da kanadı da buna girer.
2. Bir kutunun sınıfı yanlışsa. Örnek: helikopter içine "ucak" kutusu.
3. Kutu hedef olmayan bir şeyi sarıyorsa: insan, araç, gemi, bomba, top, duman izi ya da boşluk.
4. Kutu hedefi çok kötü sarıyorsa: hedefin yarısı dışarıda kalmış ya da kutu hedefin birkaç katı büyüklüğünde. Bunun tek istisnası yakın çekimde kareyi dolduran hedeftir.
5. Görüntü çizim, render, oyun, infografik, kolaj ya da haber ekranıysa.
6. Ne olduğundan %80 emin değilsen.

Komutlar (Bash):
```
cd /d/Users/Hakan/Desktop/Proje/Gozcu && PYTHONIOENCODING=utf-8 DENETIM_AJAN=<no> .venv-veri/Scripts/python.exe tools/veri/denetim_v2.py dkarar <n> [hatalı no ...]
```
- Sayfa görüntüsü: `D:\Users\Hakan\Desktop\Proje\Gozcu\data\havuz\denetim\v2\dogrula_NNNN.jpg`. Read ile oku; sayfayı yeniden çizme.
- Hatasız sayfa için `dkarar <n>` yaz, numara ekleme. Bu komut sayfanın doğrulandığını kaydeder.

Not (05/10): siyah köşeli döndürülmüş augment kareler kendi başına hata değildir; yalnızca kutu/sınıf/eksik hedef kurallarına bak. Eğiklik yüzünden hafif bol kutu kabul; hedefin iki katından bol ya da yarısını kaçıran kutu HATALI.

Kontrol sırası (05/10, tur 3'te kaçan hatalar yüzünden): 1) Görüntüdeki TÜM hava hedeflerini say (uzak/küçük/arka plan/kısmen görünen dahil) — biri kutusuzsa HATALI (en sık kaçan hata). 2) Sınıflar doğru mu (V-22 = ucak, uzay roketi = fuze). 3) Hedef dışı kutu / çift kutu / yarısını kaçıran ya da 2 katından bol kutu. 4) Render/kolaj/çizim/haber ekranı/oyuncak/RC model ya da %80'den az emin.
