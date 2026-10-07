"""
Çalışan eğitimi kesintiyi en aza indirerek yeni bir Colab oturumuna taşır (07/10, 24 saat sınırından önce).

  1) yeni oturum aç, veriyi ve işçiyi yükle, veriyi aç + ultralytics kur (eski oturum eğitmeye devam eder)
  2) eski oturumda bir epoch bitince eğitimi durdur, last.pt'yi indir, eski oturumu kapat
  3) last.pt'yi yeni oturuma devam.pt olarak yükle ve devam ettir (kapanış ayarları kontrol noktasında saklı)
  4) colab_durum.json'u yeni oturuma çevir

Yerel izleme (colab_egit.py) bu betikten ÖNCE durdurulmalı, SONRA yeniden başlatılmalı.

    python oturum_gecis.py --eski 11 --yeni 13
"""
import argparse
import json
import time
from pathlib import Path

import colab_egit as ce

AD = "gozcu_v2_l960"


def epoch_sor(oturum):
    rc, cikti = ce.uzak_python(oturum, "import subprocess,sys\n"
                               "print(subprocess.run([sys.executable,'/content/colab_isci.py','durum',"
                               f"{AD!r}],capture_output=True,text=True).stdout)")
    satir = next((l for l in cikti.splitlines() if l.startswith("{")), None)
    return json.loads(satir) if satir else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eski", type=int, required=True)
    ap.add_argument("--yeni", type=int, required=True)
    a = ap.parse_args()
    yerel = ce.PROJE / "runs" / AD
    ce.IS_KLASORU = str(yerel)
    eski, yeni = f"gozcu-v2-l960-{a.eski}", f"gozcu-v2-l960-{a.yeni}"
    paket = ce.PAKET / "gozcu_v2.zip"

    # 1) yeni oturumu hazırla
    rc, cikti = ce.colab("new", "-s", yeni, "--gpu", "L4", zaman_asimi=600)
    if not (rc == 0 and "READY" in cikti.upper()):
        ce.yaz(f"GEÇİŞ: {yeni} açılamadı, eski oturum değişmeden devam ediyor: {cikti[-150:]}")
        return
    ce.yaz(f"GEÇİŞ: {yeni} açıldı (L4); veri yükleniyor, {eski} eğitmeye devam ediyor")
    if not ce.parcali_yukle(yeni, paket, "/content/veri.zip"):
        ce.yaz("GEÇİŞ: veri yüklenemedi → yeni oturum kapatılıyor, eski oturum değişmeden devam")
        ce.colab("stop", "-s", yeni, zaman_asimi=300)
        return
    import subprocess
    subprocess.run(["docker", "run", "--rm", "-v", ce.GIRIS, "-v", f"{ce.PROJE / 'tools' / 'egitim'}:/kod", ce.IMAJ,
                    "upload", "-s", yeni, "/kod/colab_isci.py", "/content/colab_isci.py"],
                   capture_output=True, text=True, timeout=600)
    rc, cikti = ce.uzak_python(yeni, "import zipfile,os,subprocess,sys\n"
                               "zipfile.ZipFile('/content/veri.zip').extractall('/content/veri'); os.remove('/content/veri.zip')\n"
                               "subprocess.run([sys.executable,'-m','pip','install','-q','ultralytics==8.4.172'],check=True)\n"
                               "print('HAZIR', os.path.exists('/content/veri/data.yaml'))", zaman_asimi=900)
    if "HAZIR True" not in cikti:
        ce.yaz(f"GEÇİŞ: yeni oturum hazırlanamadı → kapatılıyor, eski devam: {cikti[-150:]}")
        ce.colab("stop", "-s", yeni, zaman_asimi=300)
        return
    ce.yaz("GEÇİŞ: yeni oturum hazır; eski oturumda epoch sonu bekleniyor")

    # 2) eski oturumda epoch sonunu bekle, durdur, last.pt indir
    d0 = epoch_sor(eski)
    e0 = d0["epoch"] if d0 else None
    while True:
        time.sleep(20)
        d = epoch_sor(eski)
        if d and e0 is not None and d["epoch"] > e0:
            break
        if d and e0 is None:
            e0 = d["epoch"]
    time.sleep(40)                            # last.pt yazımı epoch satırından hemen sonra biter
    ce.uzak_python(eski, "import os,signal,time\nfrom pathlib import Path\n"
                   "pid=int(Path('/content/egitim.pid').read_text())\n"
                   "try: os.killpg(os.getpgid(pid), signal.SIGTERM)\nexcept Exception as e: print(e)\n"
                   "time.sleep(5)\nprint('DURDU')")
    yeni_pt = yerel / "last.pt.gecis"
    yeni_pt.unlink(missing_ok=True)
    ce.colab("download", "-s", eski, f"/content/runs/{AD}/weights/last.pt", "/is/last.pt.gecis")
    if not yeni_pt.exists() or yeni_pt.stat().st_size < 1_000_000:
        ce.yaz("GEÇİŞ: HATA last.pt indirilemedi; eski oturum KAPATILMADI (elle bakılmalı)")
        return
    ce.colab("download", "-s", eski, f"/content/runs/{AD}/results.csv", f"/is/results_oturum{a.eski}.csv")
    yeni_pt.replace(yerel / "last.pt")
    ce.colab("stop", "-s", eski, zaman_asimi=300)
    ce.yaz(f"GEÇİŞ: {eski} epoch {d['epoch']} sonunda durduruldu, last.pt indirildi, oturum kapatıldı")

    # 3) yeni oturumda devam
    if not ce.parcali_yukle(yeni, yerel / "last.pt", "/content/devam.pt"):
        ce.yaz("GEÇİŞ: HATA last.pt yeni oturuma yüklenemedi (yerelde güvende); colab_egit ile devam ettirilmeli")
        return
    rc, cikti = ce.uzak_python(yeni, "import subprocess,sys\n"
                               "r=subprocess.run([sys.executable,'/content/colab_isci.py','baslat',"
                               f"{AD!r},'{{\"sabir\": 30, \"kapanis\": 10, \"epochs\": 300}}'],capture_output=True,text=True)\n"
                               "print(r.stdout[-300:], r.stderr[-500:])", zaman_asimi=900)
    ce.yaz(f"GEÇİŞ: {yeni} devam başlatıldı: {cikti.strip()[-120:]}")
    (yerel / "colab_durum.json").write_text(json.dumps({"oturum": a.yeni, "epoch": d["epoch"]}))
    ce.sonuclari_birlestir(yerel)


if __name__ == "__main__":
    main()
