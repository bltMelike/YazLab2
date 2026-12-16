import json
import os
import xml.etree.ElementTree as ET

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

SENARYO = os.getenv("SENARYO", "S1")
NORMAL_OLCEK = 0.5                 # S1: normal trafik
ZIRVE_OLCEK = 0.7                  # S2: ani talep artisi
OLAY_BASLA, OLAY_BITIR = 900, 2700  # S2 ve S3 olayinin zamani (sn)
KAZA_YOLU = "-205802840#2"         # S3: K2 girisinde kaza/yol calismasi olan yol
KAZA_HIZI = 1.5                    # olay sirasinda bu yoldaki en yuksek hiz (m/s)


eski_hizlar = {}


def senaryo_uygula(t):
    if SENARYO == "S2" and t == OLAY_BASLA:
        traci.simulation.setScale(ZIRVE_OLCEK)
    elif SENARYO == "S2" and t == OLAY_BITIR:
        traci.simulation.setScale(NORMAL_OLCEK)
    elif SENARYO == "S3" and t == OLAY_BASLA:
        for i in range(traci.edge.getLaneNumber(KAZA_YOLU)):
            serit = f"{KAZA_YOLU}_{i}"
            eski_hizlar[serit] = traci.lane.getMaxSpeed(serit)
            traci.lane.setMaxSpeed(serit, KAZA_HIZI)
    elif SENARYO == "S3" and t == OLAY_BITIR:
        for serit, hiz in eski_hizlar.items():
            traci.lane.setMaxSpeed(serit, hiz)


def yolculuk_ozeti(dosya):
    araclar = ET.parse(dosya).getroot().findall("tripinfo")
    ort = lambda alan: sum(float(a.get(alan)) for a in araclar) / len(araclar)
    return {
        "seyahat_sn": ort("duration"),
        "bekleme_sn": ort("waitingTime"),
        "durus_sayisi": ort("waitingCount"),
        "ort_hiz": sum(float(a.get("routeLength")) for a in araclar) / sum(float(a.get("duration")) for a in araclar),
        "tamamlayan_arac": sum(1 for a in araclar if float(a.get("arrival")) >= 0),
    }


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
    cikti = f"tripinfo_{SENARYO}_{int(ADAPTIF)}_{os.getenv('TOHUM', '1')}.xml"
    traci.start([program, "-c", "akcaray.sumocfg", "--seed", os.getenv("TOHUM", "1"), "--no-warnings", "--scale", str(NORMAL_OLCEK),
                 "--tripinfo-output", cikti, "--tripinfo-output.write-unfinished"])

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
        senaryo_uygula(t)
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
                print(f"{t} sn | {ad} | ortalama kuyruk {ortalama:.1f} | yeni plan: {yeni}")

    traci.close()
    sonuc = {"senaryo": SENARYO, "kontrol": "adaptif" if ADAPTIF else "sabit",
             "tohum": int(os.getenv("TOHUM", "1")), "kuyruk": toplam_kuyruk / 3600 / 3}
    sonuc.update(yolculuk_ozeti(cikti))
    os.remove(cikti)
    print(f"\n{SENARYO} {sonuc['kontrol']} | 3 kavsakta ortalama kuyruk: {sonuc['kuyruk']:.2f}")
    print("SONUC " + json.dumps(sonuc))


if __name__ == "__main__":
    calistir(gui=os.getenv("GUI", "1") == "1")
