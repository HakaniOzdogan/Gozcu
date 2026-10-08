"""v1 eğitim eğrileri: doğruluk (mAP), precision/recall ve kayıp — üç ayrı panel, tek ortak epoch ekseni."""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RUN = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "runs" / "gozcu_v1_n640")
CIKIS = RUN / "egitim_grafigi.png"

# Referans palet (light): kategorik 1-2, yüzey ve metin tonları
YUZEY, METIN, METIN2, IZGARA = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e0"
S1, S2 = "#2a78d6", "#eb6834"

satirlar = list(csv.DictReader(open(RUN / "results.csv", encoding="utf-8")))
s = {k.strip(): [float(r[k]) for r in satirlar] for k in satirlar[0]}
ep = s["epoch"]
fitness = [0.1 * a + 0.9 * b for a, b in zip(s["metrics/mAP50(B)"], s["metrics/mAP50-95(B)"])]
en_iyi = max(range(len(ep)), key=lambda i: fitness[i])

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": IZGARA,
                     "axes.labelcolor": METIN2, "xtick.color": METIN2, "ytick.color": METIN2})
fig, eksenler = plt.subplots(3, 1, figsize=(11, 11), sharex=True, facecolor=YUZEY,
                             gridspec_kw={"height_ratios": [1.3, 1, 1]})

paneller = [
    ("Doğruluk (doğrulama seti)", [("mAP50", "metrics/mAP50(B)", S1), ("mAP50-95", "metrics/mAP50-95(B)", S2)], (0, 1)),
    ("Precision ve recall (doğrulama seti)", [("Precision", "metrics/precision(B)", S1),
                                              ("Recall", "metrics/recall(B)", S2)], (0, 1)),
    ("Kutu kaybı (düşük = iyi)", [("Eğitim", "train/box_loss", S1), ("Doğrulama", "val/box_loss", S2)], None),
]
for ax, (baslik, seriler, ylim) in zip(eksenler, paneller):
    ax.set_facecolor(YUZEY)
    ax.grid(axis="y", color=IZGARA, linewidth=0.8)
    ax.set_axisbelow(True)
    for yan in ("top", "right"):
        ax.spines[yan].set_visible(False)
    for ad, anahtar, renk in seriler:
        ax.plot(ep, s[anahtar], color=renk, linewidth=2, label=ad, solid_capstyle="round")
        # doğrudan etiket: serinin son değeri, metin rengi (seri rengi değil)
        ax.annotate(f"{ad} {s[anahtar][-1]:.3f}", (ep[-1], s[anahtar][-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=9, color=METIN)
        ax.plot(ep[-1], s[anahtar][-1], "o", color=renk, markersize=6, markeredgecolor=YUZEY, markeredgewidth=2)
    if ylim:
        ax.set_ylim(*ylim)
    ax.set_title(baslik, loc="left", fontsize=11, color=METIN, pad=8)
    ax.legend(loc="lower right" if ylim else "upper right", frameon=False, labelcolor=METIN2, ncol=2)
    # olaylar
    ax.axvline(120.5, color=METIN2, linewidth=1, linestyle=(0, (4, 3)))
    ax.axvline(125.5, color=METIN2, linewidth=1, linestyle=(0, (1, 2)))

ax0 = eksenler[0]
ax0.annotate("Eğitim 135'e uzatıldı\n(devam: epoch 121)", (120.5, 0.12), xytext=(-8, 0),
             textcoords="offset points", ha="right", fontsize=8.5, color=METIN2)
ax0.annotate("Mosaic kapandı\n(epoch 126)", (125.5, 0.12), xytext=(6, 0), textcoords="offset points",
             fontsize=8.5, color=METIN2)
bx, by = ep[en_iyi], s["metrics/mAP50-95(B)"][en_iyi]
ax0.plot(bx, by, "o", color=S2, markersize=9, markeredgecolor=METIN, markeredgewidth=1.5, zorder=5)
ax0.annotate(f"En iyi model (best.pt)\nepoch {int(bx)}: mAP50-95 {by:.3f}", (bx, by), xytext=(-150, -55),
             textcoords="offset points", fontsize=9, color=METIN,
             arrowprops={"arrowstyle": "-", "color": METIN2, "linewidth": 1})
eksenler[-1].set_xlabel("Epoch")
eksenler[-1].set_xlim(0, max(ep) + 14)
fig.suptitle(f"Gözcü v1 eğitimi — YOLO11n, 640 px, {int(ep[-1])} epoch", x=0.06, ha="left",
             fontsize=14, color=METIN, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig(CIKIS, dpi=130, facecolor=YUZEY)
print(CIKIS)
