import os
import traci

KAVSAKLAR = {
    "K1": "cluster_10753002328_12736991671_1629582107_6518033728_#19more",
    "K2": "joinedS_6518059083_cluster_2157860901_9397955434_9456768376_9456768400_#5more_cluster_6518059030_6518059065_9472228907",
    "K3": "cluster_2157860684_9523540141",
}

PENCERE = 30         # saniye
YUKSEK = 10          # ortalama kuyruk bu sayi veya ustuyse "yuksek"
DUSUK = 4            # bu sayi veya altindaysa "dusuk"
ARDISIK = 3          # kac pencere ust uste gelmeli
MIN_ARALIK = 60      # iki plan degisikligi arasi en az sure (sn)
UZATMA = float(os.getenv("UZATMA", "1.5"))   # Plan B'de yesil sure carpani
ADAPTIF = os.getenv("ADAPTIF", "1") == "1"   # 0 yapilirsa sabit zamanli calisir


def plan_b_olustur(tls):
    """Mevcut planin (Plan A) yesil surelerini uzatarak Plan B'yi tanimlar."""
    a = traci.trafficlight.getAllProgramLogics(tls)[0]
    fazlar = []
    for f in a.phases:
        yesil = "G" in f.state and "y" not in f.state
        sure = f.duration * UZATMA if yesil else f.duration
        fazlar.append(traci.trafficlight.Phase(sure, f.state))
    traci.trafficlight.setProgramLogic(tls, traci.trafficlight.Logic("planB", 0, 0, fazlar))
    traci.trafficlight.setProgram(tls, a.programID)
    return a.programID


def calistir(gui=True):
    program = "sumo-gui" if gui else "sumo"
    traci.start([program, "-c", "akcaray.sumocfg", "--seed", os.getenv("TOHUM", "1"), "--no-warnings"])

    durum = {}
    for ad, tls in KAVSAKLAR.items():
        durum[ad] = {
            "tls": tls,
            "seritler": set(traci.trafficlight.getControlledLanes(tls)),
            "plan_a": plan_b_olustur(tls),
            "plan": "A",
            "olcumler": [],
            "yuksek": 0,
            "dusuk": 0,
            "son_degisim": 0,
        }

    toplam_kuyruk = 0
    for t in range(1, 3601):
        traci.simulationStep()
        for ad, d in durum.items():
            kuyruk = sum(traci.lane.getLastStepHaltingNumber(s) for s in d["seritler"])
            d["olcumler"].append(kuyruk)
            toplam_kuyruk += kuyruk

            if t % PENCERE != 0:
                continue

            ortalama = sum(d["olcumler"]) / len(d["olcumler"])
            d["olcumler"] = []
            d["yuksek"] = d["yuksek"] + 1 if ortalama >= YUKSEK else 0
            d["dusuk"] = d["dusuk"] + 1 if ortalama <= DUSUK else 0

            yeni = d["plan"]
            if d["yuksek"] >= ARDISIK:
                yeni = "B"
            elif d["dusuk"] >= ARDISIK:
                yeni = "A"

            if ADAPTIF and yeni != d["plan"] and t - d["son_degisim"] >= MIN_ARALIK:
                traci.trafficlight.setProgram(d["tls"], "planB" if yeni == "B" else d["plan_a"])
                d["plan"] = yeni
                d["son_degisim"] = t
                print(f"{t} sn | {ad} | ortalama kuyruk {ortalama:.1f} | Plan {yeni}'ye gecildi")

    traci.close()
    print(f"\n{'Adaptif' if ADAPTIF else 'Sabit'} | 3 kavsakta ortalama kuyruk: {toplam_kuyruk / 3600 / 3:.2f}")


if __name__ == "__main__":
    calistir(gui=os.getenv("GUI", "1") == "1")
