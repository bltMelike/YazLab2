# YazLab2

<p align="center"><b>T.C. Kocaeli Üniversitesi<br>Teknoloji Fakültesi<br>Bilişim Sistemleri Mühendisliği</b></p>
<h1 align="center">Gerçek Zamanlı Büyük Veri Tabanlı Adaptif Trafik Sinyal Kontrol Sistemi</h1>
<p align="center">Yazılım Geliştirme Laboratuvarı Dersi Projesi</p>

## İçindekiler

- [Özet](#özet)
- [1. Giriş ve Problem Tanımı](#1-giriş-ve-problem-tanımı)
- [2. Seçilen Gerçek Konum ve Yol Ağı](#2-seçilen-gerçek-konum-ve-yol-ağı)
- [3. Veri ve Senaryo Hazırlama](#3-veri-ve-senaryo-hazırlama)
- [4. Yazılım Mimarisi ve Veri Akışı](#4-yazılım-mimarisi-ve-veri-akışı)
- [5. Eşik Tabanlı Kontrol Mantığı](#5-eşik-tabanlı-kontrol-mantığı)
- [6. Deneysel Tasarım](#6-deneysel-tasarım)
- [7. Sonuçlar ve Karşılaştırma](#7-sonuçlar-ve-karşılaştırma)
- [8. Tartışma ve Sonuç](#8-tartışma-ve-sonuç)
- [Kurulum ve Çalıştırma](#kurulum-ve-çalıştırma)
- [Kaynakça](#kaynakça)

## Özet

Bu çalışmada, Kocaeli/İzmit’te birbiriyle bağlantılı üç sinyalize kavşak için eşik tabanlı adaptif sinyal kontrolü uygulayan bir prototip geliştirilmiştir. SUMO’dan TraCI ile alınan veriler Apache Kafka üzerinden aktarılmış, Spark Structured Streaming ile 30 saniyelik pencerelerde işlenmiştir. Kararlar ayrı bir servis tarafından üretilmiş, göstergeler ClickHouse’ta saklanmış ve Grafana’da izlenmiştir. Sabit zamanlı ve adaptif kontrol, üç senaryo ve üç rastgele tohumla toplam 18 koşuda karşılaştırılmıştır. Adaptif kontrol ortalama bekleme süresini normal trafikte %28,6, yüksek yoğunlukta %9,0, bozulma senaryosunda %11,7 azaltmıştır. Uçtan uca karar gecikmesi senaryo ortalaması olarak 3,9–5,1 saniyedir.

**Anahtar Kelimeler:** SUMO, Apache Kafka, ClickHouse, Grafana, Docker Compose, Spark Structured Streaming

## 1. Giriş ve Problem Tanımı

Sabit zamanlı sinyal planları, trafik talebindeki kısa süreli veya bölgesel değişimlere doğrudan uyum sağlayamaz. Talep bir yönde arttığında o yön için yeşil süre yetersiz kalabilirken, boş yönlere ayrılan süre kullanılmaz. Bu projenin amacı, makine öğrenmesi kullanmadan, ölçülebilir göstergelere dayalı bir eşik mekanizması geliştirmektir. Mekanizmanın trafik performansına ve sistem gecikmesine etkisi, sabit zamanlı kontrolle deneysel olarak karşılaştırılmıştır. Çalışma simülasyon tabanlı bir prototiptir ve saha doğrulaması içermez.

## 2. Seçilen Gerçek Konum ve Yol Ağı

Çalışma alanı Kocaeli’nin İzmit ilçesinde, Akçaray tramvay hattı çevresindedir (yaklaşık 40,766–40,772° K, 29,972–29,985° D). Yol geometrisi OpenStreetMap’ten alınmış ve SUMO netconvert 1.28.0 ile ağa dönüştürülmüştür. Dönüşümde sinyal tahmini ile kavşak birleştirme seçenekleri kullanılmış, yaya ve bisiklet yolları çıkarılmıştır.

**Tablo 1.** İncelenen Kavşakların Özellikleri

| Kavşak | Kesişen Yollar (OpenStreetMap Adları) | Faz Sayısı | Yeşil Faz Süreleri (sn) |
| --- | --- | --- | --- |
| K1 | Necip Fazıl Caddesi, Akasyalar Caddesi, Sarı Mimoza Caddesi, Akçaray hattı | 16 | 6 ve 31 |
| K2 | Salkım Söğüt Caddesi, Sarı Mimoza Caddesi, Akçaray hattı | 14 | 6 ve 7 |
| K3 | Okyanus Sokak, Bestekar Amir Ateş Caddesi | 8 | 6 ve 24 |

Kuş uçuşu uzaklık K1–K2 arasında yaklaşık 355 m, K2–K3 arasında yaklaşık 420 m’dir. Sinyal programları netconvert tarafından üretilmiştir; sahadaki gerçek sinyal süreleri değildir.

<img width="955" height="757" alt="Gorsel1" src="https://github.com/user-attachments/assets/c3c7afc9-30e4-424f-87da-a30c07f72de4" />


**Şekil 1.** Çalışma alanının OpenStreetMap haritası ve SUMO ağ görüntüsü

## 3. Veri ve Senaryo Hazırlama

Gerçek sayım verisi kullanılmamış, talep sentetik olarak üretilmiştir. SUMO randomTrips.py aracı 2 saniyede bir yolculuk olacak şekilde 1.800 yolculuk tanımlamıştır. Tüm koşular aynı rota dosyasını kullanır. Temel talep ölçeği 0,5’tir (yaklaşık 900 araç/saat).

**Tablo 2.** Trafik Senaryoları

| Senaryo | Trafik Koşulu | Uygulama | Olay Aralığı (sn) |
| --- | --- | --- | --- |
| S1-Normal | Dengeli Talep | Talep ölçeği 0,5 | Tüm Koşu |
| S2-Yüksek Yoğunluk | Ani Talep Artışı | Talep ölçeği 0,5’ten 0,7’ye çıkarılır | 900-2700 |
| S3-Bozulma | K2 bağlantısında kaza veya yol çalışması | Salkım Söğüt Caddesi’ndeki bir yol parçasında azami hız 1,5 m/s’ye düşürülür | 900-2700 |

Simülatörden her adımda (1 sn) kavşak başına kuyruk, toplam bekleme, ortalama hız ve doluluk okunmaktadır. Değerler, ışığın kontrol ettiği şeritlerden hesaplanır.

## 4. Yazılım Mimarisi ve Veri Akışı

Sistem servis tabanlıdır ve analiz ile kontrol katmanları birbirinden ayrıdır. Spark yalnızca göstergeleri hesaplar, kararı ayrı bir servis verir, sinyal değişikliğini TraCI uygular. Simülasyon verisi karara, karar ise sinyal değişikliğine dönüştürülür.

<img width="783" height="452" alt="mimari" src="https://github.com/user-attachments/assets/6f566cde-dbb2-4394-ace2-c80f26c2abce" />
**Şekil 2.** Sistem Mimarisi ve Veri Akışı

Kafka, Spark, karar servisi, ClickHouse ve Grafana Docker Compose ile başlatılır. SUMO ve simulasyon.py ana makinede çalışır.

**Tablo 3.** Bileşen ve Görevleri

| Bileşen | Sürüm | Görev |
| --- | --- | --- |
| Eclipse SUMO + TraCI | 1.28.0 | Mikroskobik simülasyon ve sinyal kontrolü |
| Apache Kafka (KRaft) | 3.8.0 | Üç topic ile mesaj aktarımı |
| Spark Structured Streaming | 3.5.3 | 30 sn pencere, 10 sn watermark, gösterge üretimi |
| Karar servisi (Python) | 3.12 | Eşik kuralları; kafka-python-ng, requests |
| ClickHouse | 24.8 | gostergeler, kararlar, calisma_ozeti tabloları |
| Grafana | 11.3.0 | Altı panel; grafana-clickhouse-datasource eklentisi |

Ana makinede ayrıca traci, Kafka istemcisi, requests ve grafik üretimi için matplotlib kütüphaneleri kullanılır. Grafana panelleri kavşakların anlık durumunu, seçili sinyal planını, kuyruk uzunluğunu, bekleme süresini, kontrol değişikliklerinin zaman çizelgesini ve uçtan uca gecikmeyi gösterir.

<img width="1268" height="567" alt="grafana" src="https://github.com/user-attachments/assets/0d1e4832-2101-43f2-8c87-bc633bcf3279" />

**Şekil 3.** Grafana Gösterge Paneli

## 5. Eşik Tabanlı Kontrol Mantığı

Spark her kavşak için 30 saniyelik pencerede ortalama kuyruğu hesaplar ve yoğunluk düzeyini belirler. Karar servisi, aynı düzey üç ardışık pencerede sürerse plan değiştirir.

**Tablo 4.** Plan Geçiş Tablosu

| Ortalama Kuyruk (Araç) | Düzey | Üç Ardışık Pencerede Sürerse |
| --- | --- | --- |
| 10 ve üzeri | Yüksek | Plan B’ye geçilir. |
| 4 ile 10 arası | Orta | Mevcut plan korunur, sayaçlar sıfırlanır. |
| 4 ve altı | Düşük | Plan A’ya dönülür. |

Yükselme (10) ve dönüş (4) eşiklerinin farklı olması hysteresis sağlar. İki plan değişikliği arasında en az 60 simülasyon saniyesi bulunur. Eşikler, ardışık pencere sayısı ve minimum aralık ortam değişkenleriyle ayarlanır.

- Plan A: kavşağın netconvert tarafından üretilen sabit programıdır.
- Plan B: tek bir yeşil fazın süresi 1,5 katına çıkarılmış programdır.

Her yeşil faz için bir Plan B önceden tanımlanır. Plan B’ye geçişte, o anda en çok bekleyen araca yeşil veren fazın programı seçilir. Faz sırası ve sarı süreleri değişmez.

## 6. Deneysel Tasarım

Her senaryo iki kontrol yaklaşımıyla ve üç tohumla koşulmuştur: 3 senaryo × 2 yöntem × 3 tohum = 18 koşu. İki yaklaşımda ağ, rota dosyası, süre ve başlangıç koşulları aynıdır.

| Parametre | Değer |
| --- | --- |
| Simülasyon Süresi | 3.600 sn (1 sn adım) |
| Rastgele Tohumlar (SUMO `--seed`) | 1, 2, 3 |
| Kontrol Yaklaşımı | Sabit zamanlı ve eşik tabanlı adaptif |
| Pencere Süresi | 30 sn |
| Adım Başına Gerçek Zaman Beklemesi | 0,05 sn |

Sabit modda da veri hattı çalışır, ancak kararlar sinyale uygulanmaz. Yüzde değişim (Adaptif − Sabit) / Sabit × 100 ile hesaplanır. Seyahat, bekleme ve duruş ortalamaları, simülasyon sonunda yolculuğunu tamamlamamış araçları da içerir. Throughput, 1 saatte yolculuğunu tamamlayan araç sayısıdır.

## 7. Sonuçlar ve Karşılaştırma

Adaptif kontrol, üç senaryoda da altı trafik metriğinin tamamında sabit zamanlı kontrolden daha iyi ortalama vermiştir. Değerler üç tohumun ortalamasıdır; S: sabit, A: adaptif.

**Tablo 5.** Sabit (S) ve adaptif (A) kontrol karşılaştırması

| Metrik | S1 S → A | S1 değişim | S2 S → A | S2 değişim | S3 S → A | S3 değişim |
| --- | --- | --- | --- | --- | --- | --- |
| Kuyruk (araç/kavşak) | 8,53 → 7,26 | −%14,9 | 11,00 → 10,82 | −%1,6 | 8,63 → 7,76 | −%10,1 |
| Bekleme (sn) | 380,1 → 271,3 | −%28,6 | 478,8 → 435,7 | −%9,0 | 402,9 → 355,5 | −%11,7 |
| Seyahat (sn) | 457,5 → 346,6 | −%24,2 | 558,8 → 513,3 | −%8,2 | 484,3 → 434,1 | −%10,4 |
| Duruş (adet/araç) | 3,49 → 3,25 | −%6,8 | 3,89 → 3,77 | −%3,0 | 3,91 → 3,54 | −%9,7 |
| Ortalama hız (m/sn) | 1,34 → 1,91 | +%42,8 | 1,03 → 1,15 | +%12,0 | 1,26 → 1,44 | +%14,5 |
| Throughput (araç/saat) | 662 → 738 | +%11,4 | 702 → 741 | +%5,5 | 654 → 688 | +%5,1 |

<img width="975" height="600" alt="bekleme" src="https://github.com/user-attachments/assets/768da948-1a50-4016-a300-c1bc2d84d232" />

**Şekil 4.** Ortalama Bekleme Süresi (sn) Grafiği

<img width="897" height="552" alt="kuyruk" src="https://github.com/user-attachments/assets/c19245a7-1c46-4239-868c-e5ffd1f6f8e4" />

**Şekil 5.** Ortalama Kuyruk Uzunluğu (Araç) Grafiği

<img width="890" height="548" alt="seyahat" src="https://github.com/user-attachments/assets/02fc1d8d-73ab-4271-9850-40ab2dff4d5d" />

**Şekil 6.** Ortalama Seyahat Süresi (sn) Grafiği

<img width="975" height="600" alt="throughput" src="https://github.com/user-attachments/assets/7b9eeb6a-20a3-4f43-9e2b-11cf2fc83d3b" />

**Şekil 7.** Throughput (Tamamlanan Araç) Grafiği

### 7.1 Sistem Performansı

**Tablo 6.** Senaryo Performansları

| Senaryo (Adaptif Koşular) | Uçtan Uca Gecikme (ms) | İşlenen kayıt/sn |
| --- | --- | --- |
| S1- Normal | 4.621 | 36,7 |
| S2- Yüksek Yoğunluk | 5.087 | 35,7 |
| S3- Bozulma | 3.926 | 35,8 |

Gecikme, penceredeki son gözlemin gönderilmesinden kararın alınıp uygulanmasına kadar geçen gerçek süredir. Sabit modda karar uygulanmadığı için bu koşular tabloya alınmamıştır. Veri akışının sürekliliği için ayrı bir kayıp veya kesinti ölçümü yapılmamıştır.

## 8. Tartışma ve Sonuç

En büyük iyileşme normal trafikte görülmüştür. Yüksek yoğunlukta kuyruk yalnızca %1,6 azalmıştır. Olası neden, ağın doygunluğa yaklaşması ve tek fazı uzatan Plan B’nin sınırlı kalmasıdır; bu ayrıca test edilmemiştir.

Gecikmenin etkisi: Koşularda saniyede yaklaşık 12 simülasyon adımı işlenmiştir. Bu nedenle 4–5 saniyelik gecikme yaklaşık 45–60 simülasyon saniyesine karşılık gelir. Aynı eşiklerin veri hattı olmadan, doğrudan TraCI ile uygulandığı yardımcı koşular (karar.py) daha düşük bekleme süreleri vermiştir.

| Ortalama Bekleme (sn), Adaptif | S1 | S2 | S3 |
| --- | --- | --- | --- |
| Doğrudan TraCI | 232,3 | 406,6 | 271,6 |
| Kafka-Spark Veri Hattı | 271,3 | 435,7 | 355,5 |

Sınırlılıklar:

- Talep sentetiktir ve sinyal programları sahadaki süreleri yansıtmaz.
- Normal senaryoda da ağ yoğundur: yaklaşık 900 araçlık talebin sabit kontrolde ortalama 662’si yolculuğunu tamamlamıştır.
- Gecikme bilgisayar hızına bağlı olduğundan sonuçlar başka bir makinede farklılaşabilir. Kavşak kimlikleri ve kaza yolu kod içinde tanımlıdır; farklı bir ağ için kodun güncellenmesi gerekir.

Sonuç: Simülasyondan veri alma, akış işleme, karar üretme ve sinyale geri besleme adımları tek bir kapalı döngüde çalıştırılmıştır. Eşik tabanlı kontrol, denenen üç senaryoda sabit zamanlı kontrole göre daha iyi trafik göstergeleri vermiştir. Gelecek çalışmada gecikmenin azaltılması ve plan sürelerinin optimize edilmesi hedeflenebilir.

## Kurulum ve Çalıştırma

### Gereksinimler

- Docker Desktop
- Eclipse SUMO 1.28.0 (`sumo` ve `sumo-gui` komutları PATH’te olmalı)
- Python 3.12
- Git
- İlk kurulumda internet bağlantısı (imajlar ve paketler indirilir)

Komutlar Windows PowerShell içindir.

### Kurulum

```powershell
git clone https://github.com/bltMelike/YazLab2
cd YazLab2
python -m pip install -r requirements.txt
docker compose up -d
docker compose ps
```

Simülasyonu başlatmadan önce servislerin açılması için yaklaşık 1 dakika bekleyin.

### Tek simülasyon çalıştırma

```powershell
cd Sumo
$env:SENARYO="S2"; $env:MOD="adaptif"; $env:TOHUM="1"; $env:GUI="1"
python simulasyon.py
```

SUMO penceresinde ▶ düğmesine basın. Panel: <http://localhost:3000> → Dashboards → Adaptif trafik sinyal kontrolü.

| Değişken | Değerler | Açıklama |
| --- | --- | --- |
| `SENARYO` | `S1`, `S2`, `S3` | Normal trafik, ani talep artışı, yol bozulması |
| `MOD` | `sabit`, `adaptif` | Sabit modda kararlar uygulanmaz |
| `TOHUM` | `1`, `2`, `3` | SUMO rastgele tohumu |
| `GUI` | `1`, `0` | Arayüzlü veya arayüzsüz çalışma |

S2 ve S3 olayları 900–2700. simülasyon saniyeleri arasında uygulanır.

### Deneylerin tekrarlanması (18 koşu)

Ana klasörde:

```powershell
foreach ($s in "S1","S2","S3") {
  foreach ($m in "sabit","adaptif") {
    foreach ($t in 1,2,3) {
      powershell -ExecutionPolicy Bypass -File .\deney_calistir.ps1 -Senaryo $s -Mod $m -Tohum $t
    }
  }
}
python rapor_tablolari.py
```

Tablolar ve grafikler `rapor_cikti/` klasörüne yazılır (mevcut dosyaların üzerine). Gecikme bilgisayar hızına bağlı olduğundan sonuçlar makineden makineye farklılaşabilir.

### Eşik ayarları

`.env.example` dosyasını `.env` adıyla kopyalayıp değerleri değiştirin, ardından `docker compose up -d` komutunu yeniden çalıştırın.

| Değişken | Varsayılan | Açıklama |
| --- | --- | --- |
| `ESIK_DUSUK` | 4 | Düşük yoğunluk eşiği (araç) |
| `ESIK_YUKSEK` | 10 | Yüksek yoğunluk eşiği (araç) |
| `ARDISIK` | 3 | Plan değişimi için ardışık pencere sayısı |
| `MIN_ARALIK` | 60 | İki değişiklik arası en az süre (simülasyon sn) |

### Klasör yapısı

| Yol | İçerik |
| --- | --- |
| `Sumo/` | Yol ağı, rotalar, simülasyon ve kontrol kodları |
| `spark/` | Pencereli gösterge hesaplama |
| `karar_servisi/` | Eşik ve hysteresis kuralları |
| `clickhouse/` | Tablo tanımları |
| `grafana/` | Veri kaynağı ve panel tanımları |
| `rapor_cikti/` | Karşılaştırma tabloları ve grafikler |

### Sistemi durdurma

```powershell
docker compose down
```


## Kaynakça

1. Kocaeli Üniversitesi, “Yazılım Geliştirme I, 2. Proje Dosyası: Gerçek Zamanlı Büyük Veri Tabanlı Adaptif Trafik Sinyal Kontrol Sistemi”, 2026–2027 Güz Dönemi.
2. “YazLab2 GitHub Deposu”, https://github.com/bltMelike/YazLab2
3. Eclipse Foundation, “SUMO Documentation”, https://sumo.dlr.de/docs/
4. Apache Software Foundation, “Apache Kafka”, https://kafka.apache.org/
5. Apache Software Foundation, “Apache Spark”, https://spark.apache.org/
6. ClickHouse Inc., “ClickHouse Documentation”, https://clickhouse.com/docs/
7. Grafana Labs, “Grafana Documentation”, https://grafana.com/docs/
8. Docker Inc., “Docker Compose”, https://docs.docker.com/compose/
9. OpenStreetMap katkıcıları, “OpenStreetMap”, https://www.openstreetmap.org
