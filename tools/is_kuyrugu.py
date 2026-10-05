"""
Makine iş kuyruğu: denetim gerektirmeyen uzun işleri (indirme, parmak izi, GPU önerileri, sayfa çizimi...) sırayla,
Claude'dan bağımsız çalıştırır. Kullanıcı kuralı: limit %90'a gelince Claude bu kuyruğu doldurur; sistem asla boş
beklemez. Claude dursa da (limit) kuyruk çalışmaya devam eder.

    python tools/is_kuyrugu.py ekle <ad> "<komut>"     # kuyruğun sonuna iş ekle (aynı ad ikinci kez eklenmez)
    python tools/is_kuyrugu.py calistir                # yürütücü (arka planda bir tane; ikinci kopya hemen çıkar)
    python tools/is_kuyrugu.py durum                   # bekleyen / çalışan / biten / hatalı işler

Dosyalar: kuyruk/isler.jsonl (iş listesi), kuyruk/durum.json (kim bitti), kuyruk/log/<ad>.log, kuyruk/yurutucu.pid
Komutlar proje klasöründe kabukla çalışır; bir iş hata verirse kaydedilir ve sıradakine geçilir.
Yürütücü yeni iş gelmezse BOS_BEKLEME_SA saat sonra kendiliğinden kapanır.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

PROJE = Path(__file__).resolve().parent.parent
KLASOR = PROJE / "kuyruk"
ISLER = KLASOR / "isler.jsonl"
DURUM = KLASOR / "durum.json"
PID = KLASOR / "yurutucu.pid"
BOS_BEKLEME_SA = 12


def _zaman():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def isler() -> list[dict]:
    if not ISLER.exists():
        return []
    return [json.loads(l) for l in ISLER.read_text(encoding="utf-8").splitlines() if l.strip()]


def durum() -> dict:
    try:
        return json.loads(DURUM.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def durum_yaz(d: dict):
    gecici = DURUM.with_suffix(".tmp")
    gecici.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(DURUM)


def ekle(ad: str, komut: str):
    KLASOR.mkdir(exist_ok=True)
    if any(i["ad"] == ad for i in isler()):
        print(f"zaten kuyrukta: {ad}")
        return
    with open(ISLER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ad": ad, "komut": komut, "eklendi": _zaman()}, ensure_ascii=False) + "\n")
    print(f"eklendi: {ad}")


def _calisiyor_mu(pid: int) -> bool:
    if os.name == "nt":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def calistir():
    KLASOR.mkdir(exist_ok=True)
    (KLASOR / "log").mkdir(exist_ok=True)
    if PID.exists():
        try:
            eski = int(PID.read_text())
            if eski != os.getpid() and _calisiyor_mu(eski):
                print(f"yürütücü zaten çalışıyor (pid {eski})")
                return
        except ValueError:
            pass
    PID.write_text(str(os.getpid()))
    # Önceki yürütücü öldürüldüyse (ör. bellek baskısı) yarım kalan işler yeniden sıraya girer
    d = durum()
    yarim = [ad for ad, s in d.items() if s.get("durum") == "calisiyor"]
    if yarim:
        for ad in yarim:
            del d[ad]
        durum_yaz(d)
        print(f"{_zaman()} yarım kalan işler yeniden sırada: {', '.join(yarim)}", flush=True)
    son_is = time.time()
    try:
        while True:
            d = durum()
            sira = [i for i in isler() if i["ad"] not in d]
            if not sira:
                if time.time() - son_is > BOS_BEKLEME_SA * 3600:
                    print(f"{_zaman()} {BOS_BEKLEME_SA} saattir yeni iş yok, kapanıyor", flush=True)
                    return
                time.sleep(30)
                continue
            i = sira[0]
            d[i["ad"]] = {"durum": "calisiyor", "basladi": _zaman()}
            durum_yaz(d)
            print(f"{_zaman()} BAŞLADI {i['ad']}", flush=True)
            with open(KLASOR / "log" / f"{i['ad']}.log", "a", encoding="utf-8") as log:
                ortam = {**os.environ, "PYTHONIOENCODING": "utf-8"}
                rc = subprocess.run(i["komut"], shell=True, cwd=PROJE, stdout=log, stderr=subprocess.STDOUT,
                                    env=ortam).returncode
            d = durum()
            d[i["ad"]] = {"durum": "bitti" if rc == 0 else "hata", "kod": rc,
                          "basladi": d.get(i["ad"], {}).get("basladi"), "bitti": _zaman()}
            durum_yaz(d)
            print(f"{_zaman()} {'BİTTİ' if rc == 0 else f'HATA ({rc})'} {i['ad']}", flush=True)
            son_is = time.time()
    finally:
        try:
            if PID.exists() and PID.read_text() == str(os.getpid()):
                PID.unlink()
        except OSError:
            pass


def goster():
    d = durum()
    for i in isler():
        s = d.get(i["ad"], {})
        print(f"{s.get('durum', 'bekliyor'):<10} {i['ad']:<28} {s.get('bitti') or s.get('basladi') or ''}")
    pid = PID.read_text() if PID.exists() else None
    print(f"yürütücü: {'çalışıyor (pid ' + pid + ')' if pid and _calisiyor_mu(int(pid)) else 'kapalı'}")


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "durum"
    if k == "ekle":
        ekle(sys.argv[2], sys.argv[3])
    elif k == "calistir":
        calistir()
    else:
        goster()
