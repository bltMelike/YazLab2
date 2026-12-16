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


def yesil_mi(faz):
    return "G" in faz.state and "y" not in faz.state


def planlari_olustur(tls):
    """Her yesil faz icin, yalnizca o fazi uzatan hazir bir Plan B tanimlar."""
    a = traci.trafficlight.getAllProgramLogics(tls)[0]
    for i, hedef in enumerate(a.phases):
        if not yesil_mi(hedef):
            continue
        fazlar = [traci.trafficlight.Phase(f.duration * UZATMA if j == i else f.duration, f.state)
                  for j, f in enumerate(a.phases)]
        traci.trafficlight.setProgramLogic(tls, traci.trafficlight.Logic(f"planB{i}", 0, 0, fazlar))
    traci.trafficlight.setProgram(tls, a.programID)
    return a


def en_yogun_faz(tls, a):
    """En cok bekleyen araca yesil veren fazin numarasi."""
    baglantilar = traci.trafficlight.getControlledLinks(tls)

    def bekleyen(i):
        seritler = {b[0] for k, grup in enumerate(baglantilar) if a.phases[i].state[k] in "Gg" for b in grup}
        return sum(traci.lane.getLastStepHaltingNumber(s) for s in seritler)

    return max((i for i, f in enumerate(a.phases) if yesil_mi(f)), key=bekleyen)


def calistir(gui=True):
    program = "sumo-gui" if gui else "sumo"
    traci.start([program, "-c", "akcaray.sumocfg", "--seed", os.getenv("TOHUM", "1"), "--no-warnings", "--scale", os.getenv("OLCEK", "0.5")])

    durum = {}
    for ad, tls in KAVSAKLAR.items():
        durum[ad] = {
            "tls": tls,
            "seritler": set(traci.trafficlight.getControlledLanes(tls)),
            "plan_a": planlari_olustur(tls),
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
                if yeni == "B":
                    program_id = f"planB{en_yogun_faz(d['tls'], d['plan_a'])}"
                else:
                    program_id = d["plan_a"].programID
                traci.trafficlight.setProgram(d["tls"], program_id)
                d["plan"] = yeni
                d["son_degisim"] = t
                print(f"{t} sn | {ad} | ortalama kuyruk {ortalama:.1f} | Plan {yeni}'ye gecildi")

    traci.close()
    print(f"\n{'Adaptif' if ADAPTIF else 'Sabit'} | 3 kavsakta ortalama kuyruk: {toplam_kuyruk / 3600 / 3:.2f}")


if __name__ == "__main__":
    calistir(gui=os.getenv("GUI", "1") == "1")