"""Tum senaryolari sabit ve adaptif kontrolle calistirip sonuclari CSV'ye yazar."""
import csv
import json
import os
import subprocess
import sys

SENARYOLAR = ["S1", "S2", "S3"]
TOHUMLAR = [1, 2, 3]
METRIKLER = ["kuyruk", "bekleme_sn", "seyahat_sn", "durus_sayisi", "ort_hiz", "tamamlayan_arac"]


def tek_deney(senaryo, adaptif, tohum):
    ortam = dict(os.environ, SENARYO=senaryo, ADAPTIF=adaptif, TOHUM=str(tohum), GUI="0")
    cikti = subprocess.run([sys.executable, "karar.py"], env=ortam, capture_output=True, text=True, check=True).stdout
    satir = next(s for s in cikti.splitlines() if s.startswith("SONUC "))
    return json.loads(satir[len("SONUC "):])


sonuclar = []
for senaryo in SENARYOLAR:
    for adaptif in ["0", "1"]:
        for tohum in TOHUMLAR:
            sonuclar.append(tek_deney(senaryo, adaptif, tohum))
            print(f"{len(sonuclar)}/18 bitti: {senaryo} {sonuclar[-1]['kontrol']} tohum {tohum}", flush=True)

with open("sonuclar.csv", "w", newline="") as f:
    yaz = csv.DictWriter(f, fieldnames=list(sonuclar[0]))
    yaz.writeheader()
    yaz.writerows(sonuclar)

print(f"\n{'Senaryo':8}{'Metrik':18}{'Sabit':>10}{'Adaptif':>10}{'Degisim':>10}")
for senaryo in SENARYOLAR:
    for metrik in METRIKLER:
        ort = {}
        for kontrol in ["sabit", "adaptif"]:
            degerler = [s[metrik] for s in sonuclar if s["senaryo"] == senaryo and s["kontrol"] == kontrol]
            ort[kontrol] = sum(degerler) / len(degerler)
        degisim = (ort["adaptif"] - ort["sabit"]) / ort["sabit"] * 100
        print(f"{senaryo:8}{metrik:18}{ort['sabit']:10.2f}{ort['adaptif']:10.2f}{degisim:+9.1f}%")
