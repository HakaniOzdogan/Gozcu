"""results.csv → artifact db yazımı için JSON (epochlar/eNNNN + egitim/durum). Yazımı Claude ArtifactData ile yapar."""
import csv, json, sys
from datetime import datetime
from pathlib import Path
ad = sys.argv[1] if len(sys.argv) > 1 else "gozcu_v2_l960"
kok = Path(r"D:\Users\Hakan\Desktop\Proje\Gozcu")
rs = [{k.strip(): v.strip() for k, v in r.items()} for r in csv.DictReader(open(kok / "runs" / ad / "results.csv", encoding="utf-8"))]
ops = []
SON = kok / "runs" / ad / "panel_son.txt"          # panele yazılmış son epoch (yazım başarılıysa Claude günceller)
yazilan = int(SON.read_text()) if SON.exists() else 0
for r in rs:
    e = int(float(r["epoch"]))
    if e <= yazilan:
        continue
    ops.append({"op": "set", "collection": "epochlar", "doc_id": f"e{e:04d}", "data": {
        "epoch": e, "p": round(float(r["metrics/precision(B)"]), 4), "r": round(float(r["metrics/recall(B)"]), 4),
        "m50": round(float(r["metrics/mAP50(B)"]), 4), "m5095": round(float(r["metrics/mAP50-95(B)"]), 4)}})
log = (kok / "data/havuz/egitim_v2.log").read_text(encoding="utf-8", errors="replace")
bitti = "EĞİTİM BİTTİ" in log
import re
# 07/10: geçiş satırları "oturum " öneki taşımıyor; hem açılan hem yeniden bağlanılan oturumu say
oturum = re.findall(r"(gozcu-v2-l\d+-\d+) (?:açıldı \(|hâlâ eğitiyor)", log)[-1:]
# 06/10: süre/CU log'dan: epoch süresi = son epoch satırları arası ortalama; CU = oturumların açık kaldığı süre × ~2
import re
olaylar = []
gun = 5                                          # egitim_v2.log 05/10 23:59 başladı
onceki = None
for l in log.splitlines():
    m = re.match(r"(\d\d):(\d\d):(\d\d) (.*)", l)
    if not m:
        continue
    t = datetime(2026, 10, gun, int(m[1]), int(m[2]), int(m[3]))
    if onceki and t < onceki:                     # gece yarısı geçişi
        gun += 1
        t = t.replace(day=gun)
    onceki = t
    olaylar.append((t, m[4]))
olaylar = [o for o in olaylar if o[0] >= datetime(2026, 10, 6, 0, 0)]
ep = [(t, int(re.match(r"epoch (\d+)", m)[1])) for t, m in olaylar if re.match(r"epoch \d+ \| kontrol", m)]
# birden çok epoch'u tek seferde indiren aralıklar (bağlantı kopukluğu) epoch sayısına bölünür
araliklar = [(b2 - a2).total_seconds() / 60 / (eb - ea) for (a2, ea), (b2, eb) in zip(ep[-6:], ep[-5:])
             if eb > ea and (b2 - a2).total_seconds() / (eb - ea) < 3600]
dk = sum(araliklar) / len(araliklar) if araliklar else None
saat = 0.0
acik = None
for t, m in olaylar:
    if " açıldı (" in m:
        if acik:
            saat += (son_t - acik).total_seconds() / 3600
        acik = t
    elif " kapatıldı" in m and acik:
        saat += (t - acik).total_seconds() / 3600
        acik, kapanis = None, t
    elif "yeniden bağlanıldı" in m:             # kapatma gerçekte olmamış (06/10 Docker kilidi): aradaki süre de açık
        if acik is None and "kapanis" in dir():
            saat += (t - kapanis).total_seconds() / 3600
        acik = acik or t
    son_t = t
if acik:
    saat += ((datetime.now() if "çalış" in (sys.argv[2] if len(sys.argv) > 2 else "çalışıyor") else son_t) - acik).total_seconds() / 3600
son = int(float(rs[-1]["epoch"])) if rs else 0
simdi = datetime.now().timestamp()
calisiyor = sys.argv[2] if len(sys.argv) > 2 else "çalışıyor"
durum = {"durum": "bitti" if bitti else calisiyor, "guncelleme": datetime.now().strftime("%d/%m %H:%M"),
         "epoch_suresi": f"{dk:.1f} dk" if dk else "—",
         "tahmini_bitis": "—" if bitti or not dk else
             f"{datetime.fromtimestamp(simdi + max(0, 140 - son) * dk * 60).strftime('%d/%m %H:%M')} – {datetime.fromtimestamp(simdi + max(0, 220 - son) * dk * 60).strftime('%d/%m %H:%M')}",
         "cu": f"~{saat * 1.54:.0f} CU ({saat:.1f} sa × 1,54)", "oturum": oturum[0] if oturum else "—"}
ops.append({"op": "update", "collection": "egitim", "doc_id": "durum", "data": durum})
Path(sys.argv[3] if len(sys.argv) > 3 else kok / "runs" / ad / "panel_batch.json").write_text(json.dumps(ops, ensure_ascii=False), encoding="utf-8")
print(len(ops), "işlem; son epoch", son, ";", durum)
