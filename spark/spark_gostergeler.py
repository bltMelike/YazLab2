"""Kafka'dan ham olcumleri okur, 30 sn'lik pencerelerde kavsak gostergelerini hesaplar,
yogunluk seviyesini (dusuk/orta/yuksek) belirler ve sonucu Kafka'ya yazar.
Karar VERMEZ ve uygulamaz; o is karar servisindedir."""
import os
import time

from pyspark.sql import SparkSession, functions as F, types as T

KAFKA = os.getenv("KAFKA_SERVERS", "kafka:19092")
GIRIS = os.getenv("GIRIS_TOPIC", "trafik-verisi")
CIKTI = os.getenv("CIKTI_TOPIC", "trafik-gostergeleri")
PENCERE = os.getenv("PENCERE", "30 seconds")
ESIK_DUSUK = float(os.getenv("ESIK_DUSUK", "4"))
ESIK_YUKSEK = float(os.getenv("ESIK_YUKSEK", "10"))

spark = (SparkSession.builder.appName("trafik-gostergeleri")
         .config("spark.sql.shuffle.partitions", "2").getOrCreate())
spark.sparkContext.setLogLevel("WARN")

sema = T.StructType([
    T.StructField("calisma_id", T.StringType()),
    T.StructField("sim_zaman", T.LongType()),
    T.StructField("gonderim_zamani", T.DoubleType()),
    T.StructField("kavsak", T.StringType()),
    T.StructField("kuyruk", T.DoubleType()),
    T.StructField("bekleme", T.DoubleType()),
    T.StructField("ort_hiz", T.DoubleType()),
    T.StructField("doluluk", T.DoubleType()),
])

ham = (spark.readStream.format("kafka")
       .option("kafka.bootstrap.servers", KAFKA)
       .option("subscribe", GIRIS)
       .option("startingOffsets", "latest")
       .load())

veri = (ham.select(F.from_json(F.col("value").cast("string"), sema).alias("v")).select("v.*")
        .withColumn("olay", F.col("sim_zaman").cast("timestamp")))

gostergeler = (veri.withWatermark("olay", "10 seconds")
               .groupBy("calisma_id", "kavsak", F.window("olay", PENCERE))
               .agg(F.avg("kuyruk").alias("kuyruk"),
                    F.avg("bekleme").alias("bekleme"),
                    F.avg("ort_hiz").alias("ort_hiz"),
                    F.avg("doluluk").alias("doluluk"),
                    F.count("*").alias("kayit"),
                    F.max("gonderim_zamani").alias("son_gonderim")))

cikti = gostergeler.select(
    "calisma_id", "kavsak",
    F.col("window.end").cast("long").alias("pencere_bitis"),
    "kuyruk", "bekleme", "ort_hiz", "doluluk", "kayit", "son_gonderim",
    F.when(F.col("kuyruk") >= ESIK_YUKSEK, "yuksek")
     .when(F.col("kuyruk") <= ESIK_DUSUK, "dusuk")
     .otherwise("orta").alias("seviye"))

(cikti.select(F.col("kavsak").cast("string").alias("key"),
              F.to_json(F.struct(*cikti.columns)).alias("value"))
 .writeStream.format("kafka")
 .option("kafka.bootstrap.servers", KAFKA)
 .option("topic", CIKTI)
 .option("checkpointLocation", f"/tmp/ckpt-{int(time.time())}")
 .outputMode("append")
 .trigger(processingTime="2 seconds")
 .start().awaitTermination())
