#!/bin/bash
# 05/10 23:20: ek testteki 5 aşırı küçük kutulu görüntüyü çıkar, sızıntı çiftinin eğitim DIŞI üyesini çıkar, yeniden kontrol, temizse eğit
cd /d/Users/Hakan/Desktop/Proje/Gozcu
export PYTHONIOENCODING=utf-8
V=data/gozcu_v2
for s in seraphim__239381 seraphim__240190 seraphim__243201 seraphim__243352 seraphim__244463; do
  rm -f $V/images/test_ek/$s.jpg $V/labels/test_ek/$s.txt; done
.venv-veri/Scripts/python.exe -u tools/veri/veri_kontrol.py $V > data/havuz/veri_kontrol_v2.log 2>&1
grep "^SIZINTI" data/havuz/veri_kontrol_v2.log | while read _ a c; do
  # a önce gelen bölüm (train<val<test<test_ek): ikinci üyeyi (c) çıkar — eğitimdeki görüntü kalır
  rm -f $V/images/$c "$V/labels/${c%.jpg}.txt"; echo "$(date +%H:%M) sızıntı: $c çıkarıldı ($a ile)" >> data/havuz/egitim_zinciri.log; done
if grep -q "^SIZINTI" data/havuz/veri_kontrol_v2.log || ! grep -q "etiket hatası: 0$" data/havuz/veri_kontrol_v2.log; then
  .venv-veri/Scripts/python.exe -u tools/veri/veri_kontrol.py $V > data/havuz/veri_kontrol_v2b.log 2>&1
  L=data/havuz/veri_kontrol_v2b.log
else L=data/havuz/veri_kontrol_v2.log; fi
if grep -q "yakın kopya (eşik 12): 0$" $L && grep -q "etiket hatası: 0$" $L; then
  echo "$(date +%H:%M) kontrol temiz, eğitim başlıyor" >> data/havuz/egitim_zinciri.log
  .venv-veri/Scripts/python.exe -u tools/egitim/colab_egit.py --ad gozcu_v2_l960 --veri $V --model yolo11l.pt --imgsz 960 >> data/havuz/egitim_v2.log 2>&1
else
  echo "$(date +%H:%M) KONTROL HÂLÂ TEMİZ DEĞİL ($L), eğitim başlatılmadı" >> data/havuz/egitim_zinciri.log
fi
