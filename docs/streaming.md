# TraCI, Kafka ve Spark Structured Streaming

## Kurulum ve servis sınırları

[Windows Git Bash komutları](../README.md#kafka-ve-spark-ile-canlı-veri-akışı) proje kökünde çalıştırılır. Projenin Compose adı `kavsakakisi`. Kalıcı Kafka verisi ve Spark checkpoint'i ayrı Docker volume'larında tutulur. Kafka yalnızca 127.0.0.1:9092 üzerinden ana makineye açılır. Konteynerler `kafka:29092` adresini kullanır. `KAFKA_BOOTSTRAP_SERVERS` istemci adresini değiştirir. PLAINTEXT dinleyiciler yerel geliştirme içindir.

| Servis | Sürüm ve işlev |
| --- | --- |
| kafka | apache/kafka:4.0.2. Tek düğüm hem controller hem broker. KRaft ve replication factor 1. Sağlık denetimi broker üzerinden topic listesini okur |
| topics | Python 3.11.14 ve confluent-kafka 2.12.2. Broker hazır olduğunda eksik topic'leri oluşturur, mevcutları korur ve partition sayısını denetler |
| spark | apache/spark:3.5.7-scala2.12-java17-python3-ubuntu. Konteynerde Scala 2.12.18, Java 17.0.16 ve Python 3.10.12 doğrulandı. local[2], 1 GB sürücü belleği |
| decision | Bağımsız eşik servisi. Yalnız threshold akışında komut üretir |
| simulation | Python 3.11.14, SUMO ve TraCI 1.29.0, confluent-kafka 2.12.2. Yalnız açıkça çağrıldığında başsız koşu yapar. Host üzerindeki outputs dizinini kullanır |

[Spark Kafka bağlayıcısı](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html) için spark-sql-kafka-0-10_2.12 ve spark-token-provider-kafka-0-10_2.12 sürümü 3.5.7, kafka-clients 3.4.1 ve commons-pool2 2.11.1 imaj oluşturulurken indirilir. Uygulama başlarken Maven çözümlemesi yapılmaz. Broker istemci protokolü gerçek veri akışıyla sınandı.

## Topic'ler

`config/streaming.json` topic adları, broker varsayılanı, yaklaşım tablosu, pencere, tetikleme ve saklama ayarlarını içerir. Mevcut topic'lerin retention değeri kurulum servisi tarafından değiştirilmez.

| Topic | Mesaj ve anahtar |
| --- | --- |
| traffic.raw | Her saniye her kavşak için bir JSON. Anahtar `run_id:junction_id` |
| traffic.metrics | Tamamlanan pencere başına bir JSON. Anahtar `run_id:junction_id` |
| traffic.events | Gerçek başlangıç, doğrulanmış şerit kapanma ve açılma ile bitiş. Anahtar `run_id` |
| traffic.dlq | Geçersiz veya yinelenen girdinin ham içeriği, hata nedeni, kaynak topic, partition ve offset. Anahtar `partition:offset` |
| traffic.control | Eşik koşularında karar servisi her kavşak ve pencere için bir karar yazar. Anahtar `run_id:junction_id` |

Üç partition kavşakların farklı partition'lara dağılabilmesine olanak verir. Anahtarların aynı partition'a düşmesi mümkündür. Sıra yalnız bir partition içinde sağlanır. Farklı topic'lerde teslim sırası garanti edilmez. 24 saatlik saklama yerel disk kullanımını sınırlar ve kısa süreli tekrar okumaya olanak verir. Kafka eski segmentleri anında silmeyebilir. Tek broker donanım arızasına karşı yedeklilik sunmaz.

```bash
docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:29092 --describe --topic 'traffic.*'
docker compose exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:29092 --topic traffic.metrics --from-beginning --max-messages 1
docker compose logs -f spark
```

## Trafik ve sistem zamanları

`pilot.py` TraCI aboneliklerini normal şekilde okur. `streaming/producer.py` bunlardan şerit ayrıntılarını ve trafik ışığı durumunu oluşturur. Her çalışma ve replay yeni bir UUID alır. `event_id` koşu, kavşak ve adım birleşimidir. `total_steps` son kısa pencerenin sınırını belirler. `simulation_step` ve `simulation_time_s` bir saniyelik adımın sonundaki 1 tabanlı değerlerdir. Adım 101, [100,101) simülasyon aralığını temsil eder. Pencere boyu W için başlangıç floor((adım − 1)/W) × W, bitiş min(başlangıç + W, total_steps) olur. [100,110) penceresi 101–110 ölçümlerinden oluşur.

`produced_at_utc` ölçüm mesajı oluşturulurken, `processed_at_utc` Spark sürücüsü sonucu yayıma hazırlarken yazılır. Olaylarda `event_timestamp_utc` kullanılır. Bu zamanlar pencere gruplamasına girmez. UTC farkı yayın sonrasındaki Kafka onayını veya karar uygulama süresini içermez. Host ve Docker saatlerinin senkron olması gerekir.

S3 olayları yalnız TraCI izinleri doğrulandıktan sonra `lane_closed` ve `lane_opened` olarak gönderilir. `affected_lane` şerit kimliğini taşır. Başlangıç ve bitiş mesajlarında bu alan null olur. `success` simülasyon tarafındaki sonucu belirtir. Bitiş olayı Spark'ın tamamlandığını garanti etmez.

## Gerçek mesaj örnekleri

Aşağıdaki iki JSON, S1 seed 101 kabul testinde Kafka'dan okunan aynı kavşak ve pencereye aittir. Yer kazanmak için bir şerit ve bir yaklaşım gösterilmiştir.

### traffic.raw

```json
{
  "schema_version": 1,
  "run_id": "9d47e4b21c6d47e18bbb4fef7e7d282c",
  "scenario": "S1",
  "seed": 101,
  "control_method": "fixed",
  "total_steps": 1200,
  "event_id": "9d47e4b21c6d47e18bbb4fef7e7d282c:K1:269",
  "simulation_step": 269,
  "simulation_time_s": 269,
  "produced_at_utc": "2026-12-20T23:22:05.928477+00:00",
  "junction_id": "K1",
  "signal_id": "GS_cluster_1704693650_1866350919_38920778_671564358",
  "current_plan": "fixed",
  "current_phase": 8,
  "phase_state": "rrrrrryyyyrrrrrryyyyrrrrrrr",
  "vehicle_count": 21,
  "halted_count": 11,
  "waiting_time_s": 377.0,
  "mean_speed_m_s": 5.322033936775488,
  "occupancy_pct": 17.993008431009663,
  "lanes": [
    {
      "lane_id": "143308542#8_1",
      "edge_id": "143308542#8",
      "approach_id": "main_forward",
      "length_m": 131.86,
      "vehicle_count": 7,
      "halted_count": 6,
      "waiting_time_s": 207.0,
      "mean_speed_m_s": 1.9657442618923453,
      "occupancy_pct": 26.54330350371606
    }
  ],
  "incident_active": false
}
```

### traffic.metrics

```json
{
  "schema_version": 1,
  "run_id": "9d47e4b21c6d47e18bbb4fef7e7d282c",
  "scenario": "S1",
  "seed": 101,
  "control_method": "fixed",
  "junction_id": "K1",
  "signal_id": "GS_cluster_1704693650_1866350919_38920778_671564358",
  "sample_count": 10,
  "mean_queue": 11.0,
  "max_queue": 11,
  "mean_waiting": 338.5,
  "mean_waiting_per_vehicle": 19.91176470588235,
  "mean_speed": 4.265250941613692,
  "mean_occupancy": 14.419496785062023,
  "mean_vehicles": 17.0,
  "metric_id": "9d47e4b21c6d47e18bbb4fef7e7d282c:K1:260:270",
  "window_start_s": 260,
  "window_end_s": 270,
  "approaches": {
    "main_forward": {
      "sample_count": 10,
      "mean_queue": 11.0,
      "max_queue": 11,
      "mean_waiting": 338.5,
      "mean_waiting_per_vehicle": 29.69298245614035,
      "mean_speed": 0.49367289936208963,
      "mean_occupancy": 21.491807451766945,
      "mean_vehicles": 11.4
    }
  },
  "incident_active": false,
  "first_produced_at_utc": "2026-12-20T23:22:05.888416+00:00",
  "last_produced_at_utc": "2026-12-20T23:22:05.934450+00:00",
  "processed_at_utc": "2026-12-20T23:22:16.131982+00:00"
}
```

## Ölçüm kapsamı

OSM ağındaki otomobillere açık sinyal giriş şeritleri tekilleştirilir. K1'de Newtonstraße ve Gottfried-Leibniz-Straße, K2'de Groß-Berliner Damm ve K3'te Am Studio yan yollardır. Ana yol iki yönüyle izlenir. K3'te 81639675#1 ve 670062909#1 farklı kontrollü kesimlerdir. İkincisi main_reverse_exit olarak ayrı tutulur. Aynı araç farklı saniyelerde farklı kesimlerde görülebilir. Bu sayılar benzersiz yolculuk sayısı olarak toplanmamalı. S3'te kapalı şerit de ölçüm kümesinde kalır.

Her pencere için N ölçüm, C toplam araç gözlemi, B toplam anlık bekleme olsun. Yaklaşım hesaplarında önce aynı yaklaşımın şeritleri tek bir adımda birleştirilir.

| Alan | Hesap |
| --- | --- |
| sample_count | Tekil adım sayısı N |
| mean_queue, max_queue | Duran araçların adım ortalaması ve en yüksek sayısı (araç) |
| mean_waiting | B / N, anlık toplam bekleme ortalaması (sn) |
| mean_waiting_per_vehicle | B / C, araç gözlemi başına anlık bekleme (sn). C sıfırsa null |
| mean_speed | Σ(adım hızı × araç sayısı) / C (m/s). C sıfırsa null |
| mean_occupancy | Her adımda şerit uzunluklarıyla ağırlıklandırılan doluluk yüzdelerinin aritmetik ortalaması |
| mean_vehicles | C / N (araç) |
| incident_active | Pencerede en az bir adımda olay etkinse true |

Bekleme, o anda görülen araçların mevcut kesintisiz bekleme sürelerinden gelir. Yolculuk boyunca biriken bekleme için TripInfo kayıtları kullanılır.

## Spark işleme, tekrar ve hata yönetimi

Spark Structured Streaming Kafka kaynağını açık bir SQL şemasıyla ayrıştırır. Tetikleme hedefi bir saniye, üst sınır yaklaşık 6000 offset. DataFrame pencere sınırlarını belirler ve koşuya göre bölünür. Spark Python işçileri şema ile özgün JSON uyumunu, sayısal tutarlılığı, koşu kimliği ve tekrarları denetler. Yerel SQLite içindeki önceki eksikleri okur. İşçiler şeritleri yaklaşım ve saniye bazında birleştirir. Spark SQL `groupBy(bucket, approach)` ile örnek sayısı, ortalama ve maksimum kuyruk, bekleme, araç ağırlıklı hız ve doluluk hesaplar. Yaklaşım başına şerit sayısı ve toplam uzunluk da gönderilir.

Sürücüdeki `collect` sonucunda tamamlanmış pencereler için yalnız özetler ve adım kimlikleri bulunur. Eksikler ve DLQ kayıtları ham içerik taşıyabilir. Sürücü SQLite tek yazıcısıdır. Kafka teslimatından sonra işlemi tamamlar. Yeniden kullanılan üretici her partide bağlantı kurma yükünü azaltır. İlk JVM görevleri ve yoğun partiler hedef tetikleme süresini aşabilir. Günlükler parti kimliği, tekil kayıt, pencere, bekleyen kayıt ve varsa hata sayılarını içerir.

Yeni sorgu en eski mevcut offset'ten başlar. Sonraki açılışlarda /state/checkpoint kullanılır. Batch kimliği tamamlanmış işlemleri tekrar uygulamayı önler. Her koşu kendi adımlarına göre ilerler. Ortak bir watermark kullanılmaz. Beklenen adımların tamamı geldikten sonra son pencere de yayımlanır. Geç veya sırasız ölçüm geçerli süre içinde eksik pencereyi tamamlayabilir. Eksik pencere için sonuç uydurulmaz. Saklama süresi dolan yerel kayıtlar sonraki mikro partide temizlenir. Ölçüm gelmeyen sürede yeni durum oluşmaz. Eksik kayıt varsa doğrulayıcı zaman aşımı verir.

Üretici idempotence, acks=all, sınırlı yeniden deneme, teslimat callback'i ve flush kullanır. Kafka erişilemezse koşu hata verir. `producer.json` üretilen, onaylanan ve onaysız mesajları içerir. Teslimat ile SQLite işlemi arasında kesinti olursa aynı çıktı yeniden yayımlanabilir. Tüketiciler `metric_id` üzerinden tekilleştirmelidir. Exactly-once garantisi yoktur. Checkpoint ve SQLite birlikte korunmalıdır. Kaynak topic, şema veya pencere boyu değiştirilirken eski durumla uyumluluk değerlendirilmelidir.

Bu düzen tek Spark sürücüsü için tasarlandı. Çok makineli ölçekleme denenmedi. `--speed` üretim hızını sınırlar. Python çağrısında `run(..., kafka=True, on_window=fonksiyon)` kullanılırsa tüm kavşaklar gönderildikten sonra her pencere sonunda teslimat onayı beklenir ve fonksiyon koşu kimliği ve bitiş saniyesiyle çağrılır. Varsayılan olarak çağrı yapılmaz. Eşik modunda bu çağrı [kontrol tüketicisine](control.md) ayrılır.

## Doğrulama

`python -m streaming.verify <koşu-klasörü>` Kafka kayıtlarını run_id ile ayırır. Saklanan ölçümleri, son pencereyi, olayları, anahtarları, tekrarları ve yaklaşım toplamlarını kontrol eder. Kavşak CSV'sinden bağımsız formüllerle pencere sonuçlarını yeniden hesaplar. Kafka kayıtlarına erişim gerekir. Veri retention süresini aşarsa doğrulama eksik kalabilir.

`verification.json` ilk ve son örnekten itibaren gecikmeyi milisaniye cinsinden kaydeder. P50, P95 ve P99 için sıralı dizide yukarı yuvarlanmış sıra kullanılır. `raw_per_s` üreticinin gerçek çalışma süresine düşen ham kayıt sayısıdır. Araç throughput ölçümünden ayrıdır. `raw_example.json` ve `metric_example.json` aynı pencereye ait gerçek Kafka örnekleridir.

`python -m streaming.integration --restart --outage` üç gerçek koşudan sonra ayrı test kimliğiyle bozuk JSON ve yinelenen olay yollar. Spark'ın ilk adımı kalıcılaştırdığını kontrol edip servisi yeniden başlatır. İkinci adımın aynı pencereyi tamamlamasını bekler. Ardından yalnız bu Compose projesinin broker ve Spark servislerini durdurur, bağlantı hatasını doğrular ve servisleri açar. Test kayıtları test- ön eki ve integration-test senaryo etiketiyle ayrılır. Bozuk JSON, test kimliği içeren bir metindir.
