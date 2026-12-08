import csv
import traci

KAVSAKLAR = {
    "K1": "cluster_10753002328_12736991671_1629582107_6518033728_#19more",
    "K2": "joinedS_6518059083_cluster_2157860901_9397955434_9456768376_9456768400_#5more_cluster_6518059030_6518059065_9472228907",
    "K3": "cluster_2157860684_9523540141",
}

traci.start(["sumo-gui", "-c", "akcaray.sumocfg"])

with open("baseline.csv", "w", newline="") as f:
    yaz = csv.writer(f)
    yaz.writerow(["zaman", "kavsak", "kuyruk", "bekleme_sn", "ort_hiz"])

    for adim in range(3600):
        traci.simulationStep()
        if adim % 10 != 0:
            continue
        for ad, tls_id in KAVSAKLAR.items():
            seritler = set(traci.trafficlight.getControlledLanes(tls_id))
            kuyruk = sum(traci.lane.getLastStepHaltingNumber(s) for s in seritler)
            bekleme = sum(traci.lane.getWaitingTime(s) for s in seritler)
            hiz = sum(traci.lane.getLastStepMeanSpeed(s) for s in seritler) / len(seritler)
            yaz.writerow([adim, ad, kuyruk, round(bekleme, 1), round(hiz, 2)])
            if adim % 300 == 0:
                print(adim, ad, "kuyruk:", kuyruk)

traci.close()