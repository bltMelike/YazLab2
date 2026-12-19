CREATE DATABASE IF NOT EXISTS trafik;

CREATE TABLE IF NOT EXISTS trafik.gostergeler (
    olusma DateTime64(3) DEFAULT now64(3),
    calisma_id String,
    sim_zaman UInt32,
    kavsak String,
    kuyruk Float32,
    bekleme Float32,
    ort_hiz Float32,
    doluluk Float32,
    seviye String,
    kayit UInt32
) ENGINE = MergeTree ORDER BY (calisma_id, kavsak, olusma);

CREATE TABLE IF NOT EXISTS trafik.kararlar (
    olusma DateTime64(3) DEFAULT now64(3),
    calisma_id String,
    sim_zaman UInt32,
    kavsak String,
    plan String,
    ortalama_kuyruk Float32,
    uygulandi UInt8,
    gecikme_ms Float32
) ENGINE = MergeTree ORDER BY (calisma_id, kavsak, olusma);

CREATE TABLE IF NOT EXISTS trafik.calisma_ozeti (
    olusma DateTime64(3) DEFAULT now64(3),
    calisma_id String,
    senaryo String,
    kontrol String,
    tohum UInt8,
    kuyruk Float32,
    bekleme_sn Float32,
    seyahat_sn Float32,
    durus_sayisi Float32,
    ort_hiz Float32,
    tamamlayan_arac UInt32,
    kayit_saniye Float32,
    ort_gecikme_ms Float32
) ENGINE = MergeTree ORDER BY (calisma_id);
