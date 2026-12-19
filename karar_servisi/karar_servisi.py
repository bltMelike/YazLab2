"""Spark gostergelerini okur, esik + hysteresis kurallarini uygular, kararlari Kafka'ya yazar
ve gostergeleri ClickHouse'a kaydeder. SUMO'ya dogrudan dokunmaz; kararlari simulasyon
tarafi (simulasyon.py) alip TraCI ile uygular."""
import json
import os
import time

import requests
from kafka import KafkaConsumer, KafkaProducer

KAFKA = os.getenv("KAFKA_SERVERS", "kafka:19092")
GOSTERGE_TOPIC = os.getenv("GOSTERGE_TOPIC", "trafik-gostergeleri")
KARAR_TOPIC = os.getenv("KARAR_TOPIC", "kararlar")
CH_URL = os.getenv("CH_URL", "http://clickhouse:8123")
CH_USER = os.getenv("CH_USER", "trafik")
CH_PASSWORD = os.getenv("CH_PASSWORD", "trafik123")
ARDISIK = int(os.getenv("ARDISIK", "3"))
MIN_ARALIK = int(os.getenv("MIN_ARALIK", "60"))   # simulasyon saniyesi


def clickhouse_yaz(tablo, satirlar):
    govde = "\n".join(json.dumps(s) for s in satirlar)
    for _ in range(10):
        try:
            r = requests.post(CH_URL, params={"query": f"INSERT INTO trafik.{tablo} FORMAT JSONEachRow",
                                              "user": CH_USER, "password": CH_PASSWORD},
                              data=govde.encode(), timeout=5)
            if r.ok:
                return
            print("ClickHouse hatasi:", r.text[:200], flush=True)
        except requests.RequestException as e:
            print("ClickHouse'a ulasilamadi:", e, flush=True)
        time.sleep(2)


def baglan():
    while True:
        try:
            tuketici = KafkaConsumer(GOSTERGE_TOPIC, bootstrap_servers=KAFKA, group_id="karar-servisi",
                                     auto_offset_reset="latest",
                                     value_deserializer=lambda b: json.loads(b.decode()))
            uretici = KafkaProducer(bootstrap_servers=KAFKA,
                                    value_serializer=lambda v: json.dumps(v).encode())
            return tuketici, uretici
        except Exception as e:
            print("Kafka bekleniyor:", e, flush=True)
            time.sleep(3)


tuketici, uretici = baglan()
durum = {}   # (calisma_id, kavsak) -> plan, ardisik sayaclari, son degisim
print("Karar servisi hazir.", flush=True)

for mesaj in tuketici:
    g = mesaj.value
    d = durum.setdefault((g["calisma_id"], g["kavsak"]),
                         {"plan": "A", "yuksek": 0, "dusuk": 0, "son_degisim": -10**9})
    d["yuksek"] = d["yuksek"] + 1 if g["seviye"] == "yuksek" else 0
    d["dusuk"] = d["dusuk"] + 1 if g["seviye"] == "dusuk" else 0

    clickhouse_yaz("gostergeler", [{
        "calisma_id": g["calisma_id"], "sim_zaman": g["pencere_bitis"], "kavsak": g["kavsak"],
        "kuyruk": g["kuyruk"], "bekleme": g["bekleme"], "ort_hiz": g["ort_hiz"],
        "doluluk": g["doluluk"], "seviye": g["seviye"], "kayit": g["kayit"]}])

    yeni = d["plan"]
    if d["yuksek"] >= ARDISIK:
        yeni = "B"
    elif d["dusuk"] >= ARDISIK:
        yeni = "A"

    if yeni != d["plan"] and g["pencere_bitis"] - d["son_degisim"] >= MIN_ARALIK:
        d["plan"], d["son_degisim"] = yeni, g["pencere_bitis"]
        uretici.send(KARAR_TOPIC, {
            "calisma_id": g["calisma_id"], "kavsak": g["kavsak"], "plan": yeni,
            "sim_zaman": g["pencere_bitis"], "ortalama_kuyruk": g["kuyruk"],
            "son_gonderim": g["son_gonderim"]})
        print(f"{g['calisma_id']} {g['kavsak']} -> Plan {yeni} (kuyruk {g['kuyruk']:.1f})", flush=True)
