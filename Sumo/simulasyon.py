"""SUMO'yu calistirir; olcumleri Kafka'ya gonderir, karar servisinin kararlarini
Kafka'dan alip TraCI ile uygular. MOD=sabit ise kararlar uygulanmaz (baz cizgisi).

Ornek (PowerShell):  $env:SENARYO="S2"; $env:MOD="adaptif"; python simulasyon.py
"""
import json
import os
import time

import requests
import traci
from kafka import KafkaConsumer, KafkaProducer, TopicPartition

import karar as k   # senaryo, plan ve kavsak tanimlari tek yerde

KAFKA = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
GIRIS_TOPIC = os.getenv("GIRIS_TOPIC", "trafik-verisi")
KARAR_TOPIC = os.getenv("KARAR_TOPIC", "kararlar")
CH_URL = os.getenv("CH_URL", "http://localhost:8123")
CH_USER = os.getenv("CH_USER", "trafik")
CH_PASSWORD = os.getenv("CH_PASSWORD", "trafik123")
MOD = os.getenv("MOD", "adaptif")                 # sabit | adaptif
TOHUM = os.getenv("TOHUM", "1")
GUI = os.getenv("GUI", "1") == "1"
ADIM_BEKLEME = float(os.getenv("ADIM_BEKLEME", "0.05"))   # her simulasyon adimi sonrasi bekleme (sn)
CALISMA_ID = f"{k.SENARYO}-{MOD}-{TOHUM}-{int(time.time())}"


def clickhouse_yaz(tablo, satirlar):
    govde = "\n".join(json.dumps(s) for s in satirlar).encode()
    r = requests.post(CH_URL, params={"query": f"INSERT INTO trafik.{tablo} FORMAT JSONEachRow",
                                      "user": CH_USER, "password": CH_PASSWORD}, data=govde, timeout=5)
    if not r.ok:
        print("ClickHouse hatasi:", r.text[:200])


uretici = KafkaProducer(bootstrap_servers=KAFKA, value_serializer=lambda v: json.dumps(v).encode())
tuketici = KafkaConsumer(bootstrap_servers=KAFKA, value_deserializer=lambda b: json.loads(b.decode()))
tp = TopicPartition(KARAR_TOPIC, 0)
tuketici.assign([tp])
tuketici.seek_to_end(tp)
tuketici.poll(timeout_ms=500)

cikti = f"tripinfo_{CALISMA_ID}.xml"
traci.start(["sumo-gui" if GUI else "sumo", "-c", "akcaray.sumocfg", "--seed", TOHUM, "--no-warnings",
             "--scale", str(k.NORMAL_OLCEK), "--tripinfo-output", cikti,
             "--tripinfo-output.write-unfinished"])

durum = {}
for ad, tls in k.KAVSAKLAR.items():
    a = k.planlari_olustur(tls)
    durum[ad] = {"tls": tls, "seritler": set(traci.trafficlight.getControlledLanes(tls)), "plan_a": a}
clickhouse_yaz("kararlar", [{"calisma_id": CALISMA_ID, "sim_zaman": 0, "kavsak": ad, "plan": "A",
                             "ortalama_kuyruk": 0, "uygulandi": 1, "gecikme_ms": 0} for ad in durum])

baslangic = time.time()
mesaj_sayisi, toplam_kuyruk, gecikmeler = 0, 0, []
print(f"Calisma: {CALISMA_ID}")

for t in range(1, 3601):
    k.senaryo_uygula(t)
    traci.simulationStep()

    for ad, d in durum.items():
        kuyruk = sum(traci.lane.getLastStepHaltingNumber(s) for s in d["seritler"])
        toplam_kuyruk += kuyruk
        uretici.send(GIRIS_TOPIC, {
            "calisma_id": CALISMA_ID, "sim_zaman": t, "gonderim_zamani": time.time(), "kavsak": ad,
            "kuyruk": kuyruk,
            "bekleme": sum(traci.lane.getWaitingTime(s) for s in d["seritler"]),
            "ort_hiz": sum(traci.lane.getLastStepMeanSpeed(s) for s in d["seritler"]) / len(d["seritler"]),
            "doluluk": sum(traci.lane.getLastStepOccupancy(s) for s in d["seritler"]) / len(d["seritler"]),
        })
        mesaj_sayisi += 1

    for kayitlar in tuketici.poll(timeout_ms=0).values():
        for kayit in kayitlar:
            karar = kayit.value
            if karar["calisma_id"] != CALISMA_ID:
                continue
            d = durum[karar["kavsak"]]
            uygula = MOD == "adaptif"
            gecikme_ms = (time.time() - karar["son_gonderim"]) * 1000
            if uygula:
                if karar["plan"] == "B":
                    program = f"planB{k.en_yogun_faz(d['tls'], d['plan_a'])}"
                else:
                    program = d["plan_a"].programID
                traci.trafficlight.setProgram(d["tls"], program)
                gecikmeler.append(gecikme_ms)
            clickhouse_yaz("kararlar", [{
                "calisma_id": CALISMA_ID, "sim_zaman": t, "kavsak": karar["kavsak"], "plan": karar["plan"],
                "ortalama_kuyruk": karar["ortalama_kuyruk"], "uygulandi": int(uygula),
                "gecikme_ms": gecikme_ms}])
            print(f"{t} sn | {karar['kavsak']} | Plan {karar['plan']} | gecikme {gecikme_ms:.0f} ms"
                  f"{'' if uygula else ' (sabit modda uygulanmadi)'}")
    time.sleep(ADIM_BEKLEME)

uretici.flush()
traci.close()
sure = time.time() - baslangic
ozet = k.yolculuk_ozeti(cikti)
os.remove(cikti)
clickhouse_yaz("calisma_ozeti", [{
    "calisma_id": CALISMA_ID, "senaryo": k.SENARYO, "kontrol": MOD, "tohum": int(TOHUM),
    "kuyruk": toplam_kuyruk / 3600 / 3, "bekleme_sn": ozet["bekleme_sn"], "seyahat_sn": ozet["seyahat_sn"],
    "durus_sayisi": ozet["durus_sayisi"], "ort_hiz": ozet["ort_hiz"], "tamamlayan_arac": ozet["tamamlayan_arac"],
    "kayit_saniye": mesaj_sayisi / sure, "ort_gecikme_ms": sum(gecikmeler) / len(gecikmeler) if gecikmeler else 0}])
print(f"Bitti. Ortalama kuyruk {toplam_kuyruk / 3600 / 3:.2f} | {mesaj_sayisi / sure:.0f} kayit/sn")
