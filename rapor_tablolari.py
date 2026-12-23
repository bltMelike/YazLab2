"""ClickHouse'taki deney sonuclarindan tablo ve grafik uretir.
Kullanim:  python rapor_tablolari.py            (ClickHouse'tan okur)
           python rapor_tablolari.py --csv dosya.csv   (CSV'den okur)
Cikti: rapor_cikti/ klasorune sonuclar_ham.csv, karsilastirma.csv, karsilastirma.md, grafikler (png)"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests

CH_URL = os.getenv("CH_URL", "http://localhost:8123")
CH_USER = os.getenv("CH_USER", "trafik")
CH_PASSWORD = os.getenv("CH_PASSWORD", "trafik123")
CIKTI = "rapor_cikti"
SENARYOLAR = {"S1": "S1 Normal", "S2": "S2 Yüksek yoğunluk", "S3": "S3 Bozulma"}
# (sutun, baslik, iyi yon: -1 = dusuk iyi, +1 = yuksek iyi)
METRIKLER = [
    ("kuyruk", "Ortalama kuyruk uzunluğu (araç)", -1),
    ("bekleme_sn", "Ortalama bekleme süresi (sn)", -1),
    ("seyahat_sn", "Ortalama seyahat süresi (sn)", -1),
    ("durus_sayisi", "Araç başına duruş sayısı", -1),
    ("ort_hiz", "Ortalama hız (m/sn)", +1),
    ("tamamlayan_arac", "Throughput (tamamlanan araç)", +1),
]
SISTEM = [("ort_gecikme_ms", "Uçtan uca gecikme (ms)"), ("kayit_saniye", "İşlenen kayıt/sn")]


def oku():
    if "--csv" in sys.argv:
        satirlar = list(csv.DictReader(open(sys.argv[sys.argv.index("--csv") + 1], encoding="utf-8")))
    else:
        sorgu = ("SELECT senaryo, kontrol, tohum, kuyruk, bekleme_sn, seyahat_sn, durus_sayisi, ort_hiz, "
                 "tamamlayan_arac, kayit_saniye, ort_gecikme_ms FROM trafik.calisma_ozeti "
                 "ORDER BY senaryo, kontrol, tohum, olusma FORMAT CSVWithNames")
        r = requests.post(CH_URL, params={"user": CH_USER, "password": CH_PASSWORD}, data=sorgu.encode(), timeout=30)
        r.raise_for_status()
        satirlar = list(csv.DictReader(r.text.splitlines()))
    # ayni (senaryo, kontrol, tohum) tekrar kosulduysa sonuncuyu al
    son = {}
    for s in satirlar:
        son[(s["senaryo"], s["kontrol"], s["tohum"])] = s
    return list(son.values())


def ort(satirlar, senaryo, kontrol, alan):
    v = [float(s[alan]) for s in satirlar if s["senaryo"] == senaryo and s["kontrol"] == kontrol and s.get(alan) not in (None, "")]
    return (sum(v) / len(v), len(v)) if v else (None, 0)


def main():
    satirlar = oku()
    os.makedirs(CIKTI, exist_ok=True)
    with open(f"{CIKTI}/sonuclar_ham.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)

    tablo = []
    for sk, sad in SENARYOLAR.items():
        for alan, baslik, yon in METRIKLER:
            s, ns = ort(satirlar, sk, "sabit", alan)
            a, na = ort(satirlar, sk, "adaptif", alan)
            if s is None or a is None:
                continue
            degisim = (a - s) / s * 100
            iyilesme = degisim * yon   # pozitif = iyilesme (yon=-1: dusuk iyi)
            tablo.append([sad, baslik, round(s, 2), round(a, 2), f"{degisim:+.1f}%", f"{iyilesme:+.1f}%", min(ns, na)])
    basliklar = ["Senaryo", "Metrik", "Sabit", "Adaptif", "Değişim", "İyileşme", "Tekrar"]
    with open(f"{CIKTI}/karsilastirma.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(basliklar)
        w.writerows(tablo)
    with open(f"{CIKTI}/karsilastirma.md", "w", encoding="utf-8") as f:
        f.write("| " + " | ".join(basliklar) + " |\n|" + "---|" * len(basliklar) + "\n")
        for t in tablo:
            f.write("| " + " | ".join(str(x) for x in t) + " |\n")
        f.write("\nİyileşme: pozitif değer adaptif kontrolün sabit zamanlıdan daha iyi olduğunu gösterir.\n")
        f.write("\n**Sistem metrikleri (adaptif çalıştırmalar):**\n\n| Senaryo | Metrik | Ortalama |\n|---|---|---|\n")
        for sk, sad in SENARYOLAR.items():
            for alan, baslik in SISTEM:
                v, _ = ort(satirlar, sk, "adaptif", alan)
                if v is not None:
                    f.write(f"| {sad} | {baslik} | {v:.1f} |\n")

    renk = {"sabit": "#7f8c8d", "adaptif": "#1f77b4"}
    for alan, baslik, _ in METRIKLER:
        fig, ax = plt.subplots(figsize=(6.5, 4))
        genislik = 0.36
        for i, kontrol in enumerate(["sabit", "adaptif"]):
            degerler = []
            for sk in SENARYOLAR:
                o, _ = ort(satirlar, sk, kontrol, alan)
                degerler.append(o or 0)
            yerler = [j + (i - 0.5) * genislik for j in range(len(SENARYOLAR))]
            cubuk = ax.bar(yerler, degerler, genislik, label="Sabit zamanlı" if kontrol == "sabit" else "Eşik tabanlı adaptif", color=renk[kontrol])
            ax.bar_label(cubuk, fmt="%.1f", fontsize=8)
        ax.set_xticks(range(len(SENARYOLAR)))
        ax.set_xticklabels(SENARYOLAR.values())
        ax.set_title(baslik)
        ax.legend()
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(f"{CIKTI}/grafik_{alan}.png", dpi=150)
        plt.close(fig)
    print(f"{len(satirlar)} calistirma okundu. Ciktilar: {CIKTI}/")
    for s in SENARYOLAR:
        for k in ["sabit", "adaptif"]:
            print(f"  {s} {k}: {sum(1 for x in satirlar if x['senaryo'] == s and x['kontrol'] == k)} tekrar")


main()
