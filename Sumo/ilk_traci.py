import traci

traci.start(["sumo-gui", "-c", "akcaray.sumocfg"])
isiklar = traci.trafficlight.getIDList()
print("Isik sayisi:", len(isiklar))

for adim in range(600):
    traci.simulationStep()
    if adim % 60 == 0:
        for isik in isiklar:
            seritler = set(traci.trafficlight.getControlledLanes(isik))
            kuyruk = sum(traci.lane.getLastStepHaltingNumber(s) for s in seritler)
            print(adim, "sn |", isik, "| bekleyen arac:", kuyruk)

traci.close()