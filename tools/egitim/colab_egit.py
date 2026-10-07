"""
Colab'da eğitimi yönetir (bu bilgisayarda çalışır, Colab CLI'ı Docker içinden kullanır).

    python colab_egit.py --ad gozcu_v2_l960 --veri data\\gozcu_v2 --model yolo11l.pt --imgsz 960 --epochs 300

Döngü: oturum aç → veri (+ varsa kontrol noktası) yükle → eğitimi başlat → her ARALIK saniyede durum sor,
results.csv ve last.pt'yi indir → oturum düşerse yeni oturumda son kontrol noktasından devam → bitince
best.pt'yi indir ve oturumu kapat. Durum runs/<ad>/colab_durum.json dosyasında tutulur; script yeniden
çalıştırılırsa kaldığı yerden sürer.
"""
import argparse
import json
import subprocess
import time
import zipfile
from datetime import datetime
from pathlib import Path

PROJE = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
PAKET = Path(r"C:\Users\Hakan\gozcu_indirme\paket")
IMAJ = "gozcu-colab"
GIRIS = "colab_giris_pro:/root/.config/colab-cli"   # Colab Pro hesabının giriş anahtarı (Docker volume)
ARALIK = 300
GPU_SIRASI = ["L4"]                             # Karar (2026-10-04): v2 eğitimi L4'te. T4'e düşmek için: --gpu L4,T4
EN_FAZLA_OTURUM = 40                              # 07/10: oturum numarası 13e ulaşınca izleme çıkıyordu


def zaman():
    return datetime.now().strftime("%H:%M:%S")


def yaz(m):
    print(f"{zaman()} {m}", flush=True)


IS_KLASORU = str(PROJE / "runs")


def colab(*args, girdi: str | None = None, zaman_asimi: int = 900) -> tuple[int, str]:
    """Colab CLI'ı Docker içinde çalıştırır. Çalışma klasörü /is olarak bağlanır."""
    komut = ["docker", "run", "--rm", *(["-i"] if girdi else []),
             "-v", GIRIS, "-v", f"{IS_KLASORU}:/is", IMAJ, *args]
    try:
        p = subprocess.run(komut, input=girdi, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=zaman_asimi)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, "zaman aşımı"


def uzak_python(oturum: str, kod: str, zaman_asimi: int = 120) -> tuple[int, str]:
    return colab("exec", "-s", oturum, "--timeout", str(zaman_asimi), girdi=kod, zaman_asimi=zaman_asimi + 60)

PARCA = 45_000_000      # Colab CLI upload (contents API) ~50 MB üstünde 500 hatası veriyor (06/10): parçalı yükle


def parcali_yukle(oturum: str, yerel: Path, uzak: str) -> bool:
    """Büyük dosyayı 45 MB parçalara bölüp yükler, uzakta birleştirir; boyut tutmazsa False."""
    klasor = PAKET / f"parca_{oturum}_{yerel.name}"   # 07/10: oturuma özel (paralel yüklemeler birbirinin parçasını silmesin)
    klasor.mkdir(parents=True, exist_ok=True)
    for eski in klasor.glob("*"):
        eski.unlink()
    adlar = []
    with open(yerel, "rb") as f:
        while blok := f.read(PARCA):
            ad = f"p{len(adlar):04d}"
            (klasor / ad).write_bytes(blok)
            adlar.append(ad)
    boyut = {ad: (klasor / ad).stat().st_size for ad in adlar}
    eksik = list(adlar)
    for tur in range(4):                  # 06/10: uzaktaki klasör yükleme ortasında kayboldu → eksikleri yeniden yükle
        uzak_python(oturum, "import os; os.makedirs('/content/parca', exist_ok=True)")   # yoksa upload 500 verir
        for i, ad in enumerate(eksik):
            for deneme in range(3):
                uzak_python(oturum, "import os; os.makedirs('/content/parca', exist_ok=True)") if deneme else None
                r = subprocess.run(["docker", "run", "--rm", "-v", GIRIS, "-v", f"{klasor}:/parca", IMAJ,
                                    "upload", "-s", oturum, f"/parca/{ad}", f"/content/parca/{ad}"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
                if "Uploaded" in r.stdout + r.stderr:
                    break
                yaz(f"parça {ad} yüklenemedi (deneme {deneme + 1}): {(r.stdout + r.stderr).strip()[:80]}")
            if i % 10 == 0:
                yaz(f"yükleniyor ({tur + 1}. tur) {i + 1}/{len(eksik)}")
            if i % 6 == 5:                # 06/10: yalnızca upload yapan oturum ~22 dk'da boşta sayılıp kapandı → çekirdeği dürt
                uzak_python(oturum, "print(1)")
        _, liste = uzak_python(oturum, "import os,json\nd='/content/parca'\n"
                               "print('LISTE', json.dumps({x: os.path.getsize(d+'/'+x) for x in os.listdir(d)} "
                               "if os.path.isdir(d) else {}))")
        satir = next((l for l in liste.splitlines() if l.startswith("LISTE ")), "LISTE {}")
        uzakta = json.loads(satir[6:])
        eksik = [ad for ad in adlar if uzakta.get(ad) != boyut[ad]]
        yaz(f"uzakta {len(adlar) - len(eksik)}/{len(adlar)} parça doğru")
        if not eksik:
            break
    else:
        return False
    rc, cikti = uzak_python(oturum, "import os,shutil\n"
                            "a=sorted(os.listdir('/content/parca'))\n"
                            f"with open({uzak!r},'wb') as o:\n"
                            "    [shutil.copyfileobj(open('/content/parca/'+x,'rb'),o) for x in a]\n"
                            "shutil.rmtree('/content/parca')\n"
                            f"print('BOYUT', os.path.getsize({uzak!r}))", zaman_asimi=900)
    for eski in klasor.glob("*"):
        eski.unlink()
    beklenen = yerel.stat().st_size
    yaz(f"birleştirildi: {cikti.strip()[-60:]} (beklenen {beklenen})")
    return f"BOYUT {beklenen}" in cikti


def paketle(veri: Path, hedef: Path):
    """Veri setini zip'ler; data.yaml'ı Colab'daki sabit yola göre yeniden yazar."""
    if hedef.exists():
        return
    hedef.parent.mkdir(parents=True, exist_ok=True)
    yaml = (veri / "data.yaml").read_text(encoding="utf-8").splitlines()
    yaml = ["path: /content/veri" if l.startswith("path:") else l for l in yaml]
    with zipfile.ZipFile(hedef, "w", zipfile.ZIP_STORED) as z:          # JPEG zaten sıkışık
        z.writestr("data.yaml", "\n".join(yaml) + "\n")
        for alt in ("images", "labels"):
            for f in (veri / alt).rglob("*"):
                if f.suffix in (".jpg", ".txt") and "test_ek" not in f.parts:   # ek test yerelde değerlendirilir
                    z.write(f, f.relative_to(veri).as_posix())
    yaml_kontrol = zipfile.ZipFile(hedef).read("data.yaml").decode()
    yaz(f"paket hazır: {hedef.name} ({hedef.stat().st_size / 1e9:.2f} GB)\n{yaml_kontrol}")


def sonuclari_birlestir(yerel: Path):
    """results_oturum*.csv dosyalarını epoch numarasına göre tek results.csv'de birleştirir."""
    baslik, satirlar = None, {}
    for f in sorted(yerel.glob("results_oturum*.csv"), key=lambda p: int(p.stem.replace("results_oturum", ""))):
        icerik = f.read_text(encoding="utf-8").strip().splitlines()
        if not icerik:
            continue
        baslik = icerik[0]
        for s in icerik[1:]:
            satirlar[int(float(s.split(",")[0]))] = s           # sonraki oturum aynı epoch'u yazdıysa o geçerli
    if baslik:
        (yerel / "results.csv").write_text("\n".join([baslik] + [satirlar[e] for e in sorted(satirlar)]) + "\n",
                                           encoding="utf-8")


def main():
    global IS_KLASORU
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    ap.add_argument("--veri", required=True)
    ap.add_argument("--model", default="yolo11s.pt")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--epochs", type=int, default=300, help="üst sınır (kullanıcı kararı 2026-10-04: 300)")
    ap.add_argument("--batch", type=int, default=-1, help="-1 = AutoBatch (GPU belleğine göre otomatik)")
    ap.add_argument("--patience", type=int, default=30,
                    help="erken durma sabrı; koşul oluşunca durmaz, üstüne --kapanis epoch eklenir (colab_isci.py)")
    ap.add_argument("--kapanis", type=int, default=10, help="erken durma noktasına eklenen mozaik kapalı epoch")
    ap.add_argument("--aralik", type=int, default=ARALIK, help="durum sorma aralığı (sn)")
    ap.add_argument("--gpu", default=",".join(GPU_SIRASI), help="denenecek GPU'lar, sırayla (örn. L4,T4)")
    ap.add_argument("--ek", default="{}", help="ek Ultralytics train ayarları (JSON), ör. lr0/lrf/cos_lr/optimizer")
    ap.add_argument("--baslangic", default=None,
                    help="yerel ağırlık dosyası: eğitim bu ağırlıklardan YENİ bir koşu olarak başlar (resume değil)")
    a = ap.parse_args()
    GPU_SIRASI[:] = a.gpu.split(",")

    yerel = PROJE / "runs" / a.ad
    yerel.mkdir(parents=True, exist_ok=True)
    IS_KLASORU = str(yerel)
    durum_dosyasi = yerel / "colab_durum.json"
    durum = json.loads(durum_dosyasi.read_text()) if durum_dosyasi.exists() else {"oturum": 0, "epoch": 0}
    ayar = {"model": a.model, "imgsz": a.imgsz, "epochs": a.epochs, "batch": a.batch, "sabir": a.patience, "kapanis": a.kapanis,
            "workers": 8, "hsv_h": 0.005, "seed": 42, "plots": True, "verbose": False, **json.loads(a.ek)}
    if a.baslangic:
        ayar["model"] = "/content/baslangic.pt"
    # cache kullanılmıyor: ~15.000 görüntü x 960 px RAM'e sığmaz (~30 GB) ve oturumu çökertir
    paket = PAKET / f"{Path(a.veri).name}.zip"
    paketle(PROJE / a.veri, paket)
    (yerel / "veri.zip").unlink(missing_ok=True)

    # 06/10: bilgisayar kapanıp script yeniden başlarsa, Colab'da hâlâ çalışan eğitime yeniden bağlan
    # (yeni oturum açmak hem ilerlemeyi kaybettirir hem iki oturum CU yakar)
    baglan = False
    if durum["oturum"] > 0 and not durum.get("bitti"):
        eski = f"{a.ad.replace('_', '-')}-{durum['oturum']}"
        for deneme in range(3):               # 07/10: tek denemelik kontrol zaman aşımında yeni oturum açtırmıştı
            rc, cikti = uzak_python(eski, "import subprocess,sys\n"
                                    f"print(subprocess.run([sys.executable,'/content/colab_isci.py','durum',"
                                    f"{a.ad!r}],capture_output=True,text=True).stdout)")
            satir = next((l for l in cikti.splitlines() if l.startswith("{")), None)
            if rc == 0 and satir:
                break
            time.sleep(30)
        if not (rc == 0 and satir):
            rc2, liste = colab("sessions", zaman_asimi=120)
            if rc2 != 0 or f"[{eski}]" in liste:
                yaz(f"oturum {eski} sunucuda açık (ya da liste alınamadı) ama yanıt vermiyor → yeni oturum AÇILMIYOR, "
                    "çıkılıyor (iki oturum CU yakmasın); sonra yeniden deneyin")
                return
        if rc == 0 and satir and json.loads(satir).get("calisiyor"):
            baglan = True
            yaz(f"oturum {eski} hâlâ eğitiyor (epoch {json.loads(satir).get('epoch')}) → yeniden bağlanıldı")
        elif rc == 0 and satir:
            yaz(f"oturum {eski} açık ama eğitim çalışmıyor → kapatılıp yeni oturumda devam")
            colab("stop", "-s", eski, zaman_asimi=300)
    while durum["oturum"] < EN_FAZLA_OTURUM:
        if baglan:
            oturum, baglan, yeni_oturum = eski, False, False
        else:
            yeni_oturum = True
            durum["oturum"] += 1
            oturum = f"{a.ad.replace('_', '-')}-{durum['oturum']}"
            durum_dosyasi.write_text(json.dumps(durum))
        if yeni_oturum:
            # 1) GPU al
            acildi = False
            for deneme in range(12):
                for gpu in GPU_SIRASI:
                    rc, cikti = colab("new", "-s", oturum, "--gpu", gpu, zaman_asimi=600)
                    if rc == 0 and "READY" in cikti.upper():
                        yaz(f"oturum {oturum} açıldı ({gpu})")
                        acildi = True
                        break
                    yaz(f"{gpu} alınamadı: {cikti[-200:]}")
                if acildi:
                    break
                bekle = min(3600, 300 * (deneme + 1))
                yaz(f"GPU yok, {bekle // 60} dk sonra tekrar")
                time.sleep(bekle)
            if not acildi:
                yaz("GPU alınamadı, çıkılıyor")
                return
        try:
            if yeni_oturum:
                # 2) yükle: veri paketi (büyük dosya, ayrı bağlama ile) + işçi + varsa kontrol noktası
                if not parcali_yukle(oturum, paket, "/content/veri.zip"):
                    yaz("HATA: veri yüklenemedi → oturum kapatılıyor, çıkılıyor (boş oturum açma döngüsü olmasın)")
                    colab("stop", "-s", oturum, zaman_asimi=300)
                    return
                yaz("veri yüklendi ve boyutu doğrulandı")
                subprocess.run(["docker", "run", "--rm", "-v", GIRIS,
                                "-v", f"{PROJE / 'tools' / 'egitim'}:/kod", IMAJ,
                                "upload", "-s", oturum, "/kod/colab_isci.py", "/content/colab_isci.py"],
                               capture_output=True, text=True, timeout=600)
                if (yerel / "last.pt").exists():
                    if not parcali_yukle(oturum, yerel / "last.pt", "/content/devam.pt"):
                        yaz("HATA: kontrol noktası yüklenemedi → oturum kapatılıyor, çıkılıyor")
                        colab("stop", "-s", oturum, zaman_asimi=300)
                        return
                    yaz(f"kontrol noktası yüklendi (epoch {durum['epoch']}) → kaldığı yerden devam")
                elif a.baslangic:
                    if not parcali_yukle(oturum, Path(a.baslangic), "/content/baslangic.pt"):
                        yaz("HATA: başlangıç ağırlığı yüklenemedi → oturum kapatılıyor, çıkılıyor")
                        colab("stop", "-s", oturum, zaman_asimi=300)
                        return
                    yaz(f"başlangıç ağırlığı yüklendi ({Path(a.baslangic).name}) → yeni koşu")
                # 3) başlat
                rc, cikti = uzak_python(oturum, "import subprocess,sys,json\n"
                                        f"r=subprocess.run([sys.executable,'/content/colab_isci.py','baslat',"
                                        f"{a.ad!r},{json.dumps(json.dumps(ayar))}],capture_output=True,text=True)\n"
                                        "print(r.stdout[-500:], r.stderr[-1500:])", zaman_asimi=900)
                yaz(f"başlatma: {cikti[-300:]}")
            # 4) izle
            hata_sayaci = 0
            while True:
                time.sleep(a.aralik)
                rc, cikti = uzak_python(oturum, "import subprocess,sys\n"
                                        f"print(subprocess.run([sys.executable,'/content/colab_isci.py','durum',"
                                        f"{a.ad!r}],capture_output=True,text=True).stdout)")
                satir = next((l for l in cikti.splitlines() if l.startswith("{")), None)
                if rc != 0 or satir is None:
                    hata_sayaci += 1
                    yaz(f"durum alınamadı ({hata_sayaci}/3): {cikti[-200:]}")
                    if hata_sayaci >= 3:
                        # 06/10: zaman aşımı yereldeki Docker kilidinden de gelebilir; oturum sunucuda hâlâ
                        # listeleniyorsa sağlıklı eğitimi kapatma, beklemeye devam et
                        rc2, liste = colab("sessions", zaman_asimi=120)
                        if rc2 == 0 and f"[{oturum}]" in liste:
                            yaz("oturum sunucuda hâlâ açık → kapatılmıyor, izlemeye devam")
                            hata_sayaci = 0
                            continue
                        yaz("oturum düşmüş görünüyor → yeni oturum")
                        break
                    continue
                hata_sayaci = 0
                d = json.loads(satir)
                if d["epoch"] > durum["epoch"] or d["bitti"]:
                    # Her oturumun results.csv'si ayrı saklanır (yeni oturum yalnızca kendi epoch'larını yazar)
                    colab("download", "-s", oturum, f"/content/runs/{a.ad}/results.csv",
                          f"/is/results_oturum{durum['oturum']}.csv")
                    sonuclari_birlestir(yerel)
                    colab("download", "-s", oturum, f"/content/runs/{a.ad}/weights/last.pt", "/is/last.pt.yeni")
                    yeni = yerel / "last.pt.yeni"
                    if yeni.exists() and yeni.stat().st_size > 1_000_000:
                        yeni.replace(yerel / "last.pt")
                        durum["epoch"] = d["epoch"]
                        durum_dosyasi.write_text(json.dumps(durum))
                    yaz(f"epoch {d['epoch']} | kontrol noktası indirildi")
                if d["bitti"]:
                    for f in ("best.pt", "last.pt"):
                        colab("download", "-s", oturum, f"/content/runs/{a.ad}/weights/{f}", f"/is/{f}")
                    for f in ("args.yaml", "results.png", "confusion_matrix.png", "BoxPR_curve.png"):
                        colab("download", "-s", oturum, f"/content/runs/{a.ad}/{f}", f"/is/{f}")
                    yaz("EĞİTİM BİTTİ: best.pt indirildi")
                    durum["bitti"] = True
                    durum_dosyasi.write_text(json.dumps(durum))
                    return
                if not d["calisiyor"]:
                    yaz(f"eğitim işlemi durdu (bitmeden): {d['son']}")
                    if d["hata"]:
                        yaz("hata var, yeni oturumda son kontrol noktasından denenecek")
                    break
        finally:
            colab("stop", "-s", oturum, zaman_asimi=300)
            yaz(f"oturum {oturum} kapatıldı")
    yaz(f"en fazla oturum sayısına ({EN_FAZLA_OTURUM}) ulaşıldı")


if __name__ == "__main__":
    main()
