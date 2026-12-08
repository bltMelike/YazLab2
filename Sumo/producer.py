import json, time
import traci
from kafka import KafkaProducer

KAVSAKLAR = {
    "K1": "cluster_10753002328_12736991671_1629582107_6518033728_#19more",
    "K2": "joinedS_6518059083_cluster_2157860901_9397955434_9456768376_9456768400_#5more_cluster_6518059030_6518059065_9472228907",
    "K3": "cluster_2157860684_9523540141",
}

producer = KafkaProducer(
    bootstrap_servers="localhost:9092",
    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
)

traci.start(["sumo-gui", "-c", "akcaray.sumocfg"])
for adim in range(3600):
    traci.simulationStep()
    for ad, tls_id in KAVSAKLAR.items():
        seritler = set(traci.trafficlight.getControlledLanes(tls_id))
        mesaj = {
            "sim_zaman": adim,
            "gonderim_zamani": time.time(),
            "kavsak": ad,
            "kuyruk": sum(traci.lane.getLastStepHaltingNumber(s) for s in seritler),
            "bekleme": sum(traci.lane.getWaitingTime(s) for s in seritler),
            "ort_hiz": sum(traci.lane.getLastStepMeanSpeed(s) for s in seritler) / len(seritler),
            "doluluk": sum(traci.lane.getLastStepOccupancy(s) for s in seritler) / len(seritler),
        }
        producer.send("trafik-verisi", mesaj)
producer.flush()
traci.close()