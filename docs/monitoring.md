# Kavşak Akışı izleme merkezi

## İlk çalıştırma

Windows, Docker Desktop Linux konteynerleri ve proje kökündeki Git Bash ile çalışır. Python 3.11 sanal ortamında proje ve akış bağımlılıklarını kurun. İlk derleme imajlar ve Grafana eklentisi için internet gerektirir.

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt -r requirements-streaming.txt
docker compose config -q
docker compose up -d --build --wait --wait-timeout 180
docker compose ps -a
docker compose logs --tail 15 collector history
```

`topics` hazırlığı tamamlayınca 0 koduyla çıkar. Arşiv okuyucusu ve Kafka tüketicisi arka planda çalışır. İlk açılışta Kafka geçmişinin yüklenmesi sağlık denetiminden uzun sürebilir. Yeni bir klasörde önce gerçek koşu başlatın. Yerel sabit simülasyon tek başına Kafka'ya veri göndermez.

```bash
python pilot.py --scenario S2 --seed 405 --control threshold
```

- [Canlı trafik merkezi](http://127.0.0.1:3301/d/ka-live/canli-trafik-merkezi?kiosk) son koşuya açılır. Eşzamanlı koşularda üst menüden senaryo, yöntem, tohum ve kimlik önekiyle belirli bir koşu seçin. **Tamamlandı** son ölçümü, **Kesildi** başarısız bitişi, **Gecikmiş** bitiş gelmeden 15 gerçek saniye boyunca yeni ölçüm alınmadığını gösterir. Simülasyon çok yavaşlatılırsa gecikme uyarısı normal olabilir.
- [Deney karşılaştırması](http://127.0.0.1:3301/d/ka-compare/deney-karsilastirmasi?kiosk) eşleşen deneyleri ve tekil sonuçları gösterir. Senaryo, tohum ve deney üstteki çiftleri de süzer. Sonuç yöntemi yalnız tekil tabloları süzer. Bir yöntem tek başına çalıştırıldıysa eşli grafikte yer almaz. Yeni sonuçlar için sayfayı yenileyin.
- [Sistem performansı](http://127.0.0.1:3301/d/ka-system/sistem-performansi?kiosk) seçilen koşunun Kafka kayıtlarını, pencere ve karar sayılarını, doğrulanmış geçişleri, gecikmeleri, saat uyarılarını ve bitiş denetimlerini gösterir. Veri kalitesi ve servis görünümleri tüm sistemi kapsar.

Grafana 12.3.1 ve [resmi ClickHouse eklentisi 4.23.5](https://grafana.com/docs/plugins/grafana-clickhouse-datasource/latest/configure/) kullanılır. Veri kaynağı kimliği `traffic`. Kullanıcı adı ve parola gerekmez. Yalnız `127.0.0.1:3301` üzerinden anonim Viewer erişimi vardır. Yerel makinedeki diğer kullanıcılar da verileri okuyabilir. ClickHouse 25.8.12.129 yalnız özel Docker ağındadır. Host portu açılmaz. Grafana hesabının sadece SELECT, aktarıcının SELECT ve INSERT yetkisi vardır. Bu parolasız geliştirme yapılandırmasını dış ağa açmayın. Paylaşılan sunucuda kimlik doğrulaması, TLS ve sır yönetimi gerekir.

## Trafik göstergelerini okuma

K1, K2, K3 için yeşil düşük, amber orta, kırmızı yüksek yoğunluk demektir. Eşik modunda son kararın seviyesi gösterilir. Sabit modda son Spark penceresinin aynı ölçekle hesaplanan anlık sınıfı gösterilir. Bu hesap izleme amaçlıdır. Sabit modda sinyal komutu üretilmez. Durum kartı ile anlık kuyruğun farklı görünmesi mümkündür. Karar geçmiş pencereyi ve hysteresis durumunu içerir.

Sinyal ve hareket bilgisi son TraCI örneğinden gelir. Hareket sütunu o grupta hizmet alan temel yönü özetler. Tüm eşzamanlı dönüş ve yaya izinlerini görmek için [bağlantı dizilerine](../control/network.json) bakın. K3'te kısa ters yön çıkışı birden fazla grupta açıktır. Bekleme bir araç gözlemi başına anlık saniyedir. Araç yoksa hız ve araç başına bekleme tanımsızdır. Çizgiler 10 simülasyon saniyelik gruplarda ortalama kuyruğu ve araç gözlemiyle ağırlıklandırılmış beklemeyi gösterir. Son grup devam eden ölçümleri içerebilir.

Canlı ve sistem ekranları 5 saniyede bir sorgulanır. Her ekranda koşuya ait paneller [Grafana Dashboard veri kaynağıyla](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/share-query/) tek sorgunun sonucunu paylaşır. Son koşuyu en yeni run_start olayı belirler. İlk ölçüm gelene kadar önceki koşuya dönülmez. İki açık sekme farklı anları okuyabilir. Koşuyu sabitlemek için menüden kimliğini seçin. Kafka konuları ayrı zamanlarda yazıldığı için henüz tamamlanmayan pencereler, kararlar ve kabuller farklı sayılarda olabilir. Sayaçlar eşitlenmez. Kiosk bağlantıları projeksiyon için gezinme çubuklarını kaldırır. Harita SUMO ağındaki yol ve kavşak koordinatlarından üretilmiş sabit SVG'dir. Yanındaki kartlar haritadaki aynı kavşak kodlarıyla gerçek yoğunluk sınıflarını gösterir. 100 m ölçeği ağın yerel metre koordinatlarına dayanır. Veri [© OpenStreetMap katkıcıları, ODbL](https://www.openstreetmap.org/copyright). Harita internet karosu kullanmaz. Araç konumları çizilmez.

## Veri akışı ve güvenilirlik

Kontrol zincirinin karar ve uygulama adımları [kontrol belgesinde](control.md) anlatılır. İzleme bu zincirin yanından okur.

1. `collector`, `traffic-clickhouse-v1` grubuyla beş Kafka topic'ine abone olur. Her saniye en fazla 2.500 iletilik parti alır. Önceden var olan Spark ve karar tüketicilerinin offset'lerini kullanmaz.
2. Şema, sayısal tutarlılık, kimlik ve zaman kontrolleri uygulanır. Uygulama geri bildirimi sonraki ham ölçümde, son pencere yanıtları bitiş olayında taşınır. Karar kabul edilmesi ile TraCI uygulaması ayrı kayıtlardır. Yalnız geri okuması doğrulanan değişiklikler action olur.
3. JSONEachRow yazımı başarıyla tamamlanınca Kafka offset'i kaydedilir. Hata olursa süreç yeniden başlar ve son onaylanan konumdan devam eder. ClickHouse'un kapanması SUMO'da veritabanı beklemesi yaratmaz. Kafka verisi saklama süresini aşarsa eksik kayıt kalabilir. Kafka ve ClickHouse arasında atomik işlem garantisi yoktur.
4. `history` salt okunur `outputs/experiments` dizinini başlangıçta ve 20 saniyede bir inceler. manifest.json ve runs.csv güncellenince tamamlanmış deneylerin girdilerini, sonuçlarını ve varsa kontrol kayıtlarını doğrular. Hatalar `docker compose logs history` içinde Atlandı ile gösterilir. Tekil pilot çalışmaları tarihsel toplu karşılaştırmaya eklenmez.
5. Arşiv okuyucusu çalışma dizini sınırını, manifest ve CSV alanlarını, rota ile config içerik özetlerini, varsa talep ve olay özetlerini, araç sayısı dengesini, producer onaylarını ve uygulama CSV'sini kontrol eder. Ağ özeti çalıştırma sırasında hesaplanmış manifest kaydından alınır. Geçmiş ağa ait dosya yeniden üretilemez. Arşivde Kafka kimliği olmayan eski yerel sabit sonuçlar deney ve klasörden türetilen kararlı archive- kimliğini alır. Bunlar Kafka sayımlarına girmez.

Tekrar taramak için aşağıdaki komutu kullanın. Değişmeyen girdiler aynı kimlikleri üretir. Kayıtları silmek veya Kafka offset'lerini sıfırlamak gerekmez.

```bash
docker compose run --rm --no-deps history python -m monitoring.history
```

## ClickHouse veri modeli

[Şema](../monitoring/schema.sql) boş trafik volume'u ilk kez başlatıldığında uygulanır. Mevcut volume'lar korunur. İleride kolon değişikliklerinde ayrıca sürüm geçişi gerekir. `traffic.records` fiziksel ReplacingMergeTree tablosudur. Tür, run_id, senaryo, tohum, yöntem, kavşak ve olay kimliğiyle sıralanır. Kafka kaydının önceliği 2, arşivin 1'dir. Panel sorguları birleştirme beklemeden FINAL ile tekil kayıtları okur. Doğrudan fiziksel tablo üzerinde FINAL kullanmadan yapılan sayım geçici tekrar içerebilir.

| Görünüm | İçerik |
|---|---|
| samples | Saniyelik gerçek ölçümler, şerit ayrıntıları, aktif plan ve faz |
| windows | Spark göstergeleri, yaklaşım değerleri, pencere bitişi ve işleme farkı |
| decisions | İstenen plan, yoğunluk sınıfı, eşik gerekçesi ve karar kimliği |
| actions | Gerçek uygulama, önceki ve yeni plan, TraCI doğrulama zamanı |
| performance | Karar kabulü, zaman kaynağı, işleme, iletim ve uçtan uca süre |
| events, runs | Başlangıç, olay, bitiş ve son veri zamanı |
| results | Deney kimliği, girdi imzası, trafik, emisyon ve kontrol sonuçları |
| comparison | Aynı deney ve uyumlu girdilerde sabit yönteme karşı eşleşmiş yüzdeler |

Özgün ileti payload içinde saklanır. at_ms UTC Unix milisaniyesi, sim_s simülasyon saniyesidir. İçe aktarılan sonuç satırında zaman yalnız summary.json dosya değiştirme zamanıdır. invalid, duplicate ve dlq kalite sınıflarıdır. Önceki sürümün total_steps alanı eksik pencereleri ayrı gösterilir. Spark DLQ ve tüketici doğrulaması aynı kusuru farklı aşamalarda görebilir. Bu sayıları toplamak benzersiz hata sayısını vermez. Yabancı koşu mesajları kontrol hatası olarak sayılmaz.

Eşleştirme aynı deney klasörü, senaryo, seed, ağ, rota, config ve adım süresi imzasını gerektirir. Config içinde başlangıç sinyalleri, simülasyon süresi, talep ve olay bilgisi bulunur. Yüzde farkı 100 × (yöntem − sabit) / sabit formülüyle hesaplanır. Özetler her geçerli çiftin yüzdesini eşit ağırlıkla ortalar. Bekleme, kuyruk ve CO₂ azalışı yeşil iyileşme, artışı kırmızı kötüleşmedir. Sıfır payda ve eksik ölçüm ortalamaya girmez. Hiç geçerli çift yoksa Eşleşme yok yazılır. Akış aktif talep döneminde araç/saat, CO₂ model tahminidir.

## Saatler ve performans

Üretim ve karar kabulü aynı Python sürecinde ölçüldüğünden yeni koşularda time.monotonic_ns farkı kullanılır. Her kavşağın pencere sonundaki son ham iletisi Kafka'ya verilmeden hemen önce sayaç alınır. Arşivde bu alan yoksa aynı makinenin iki UTC damgası kullanılır. İki kaynak sistem panelinde ayrılır. Uçtan uca karar süresi TraCI için güvenli çevrim beklemesini içermez.

Spark ve Windows arasındaki işleme farkı ile kontrol iletimi ayrı sistem saatlerine bağlıdır. Negatifleri silmek, sıfırlamak veya mutlak değere çevirmek doğru değildir. Sistem ekranında bu ölçümler uyarının altında, negatif adetleri ve en düşük iletim farkıyla ayrı gösterilir. Pozitif çapraz saat farklarının doğruluğu da garanti edilmez. Hız, Kafka üzerinden gelen tekil Spark sonuçlarında ilk çıktı milisaniyesinden sonraki sample_count toplamının ilk ve son processed_at_utc arasındaki gerçek saniyeye bölümüdür. İlk andaki çıktılar başlangıç sayacıdır. Ölçüm koşu boyunca biriken ortalamadır. Sonuç yoksa Spark bekleniyor, süre bir saniyeden kısaysa Ölçüm sürüyor gösterilir. Servis tablosunda Kafka üstveri yanıtı 15 saniyede bir sınanır. Spark ve karar servisinde son çıktı alımı gösterilir. Konteyner sağlığı için `docker compose ps` kullanın.

## Kabul testleri

```bash
python -m unittest discover -s tests -v
python experiments.py --control both --seeds 404
```

Yeni deney klasörünün adını kullanın. Arşiv taramasının bitmesini bekleyin veya elle çalıştırın. İlk komut Kafka saklama süresi içindeki koşuları doğrular. İkinci komut gerçek ClickHouse satırlarını ve Grafana sorgularını denetler.

```bash
docker compose run --rm --no-deps history python -m monitoring.history
python -m control.integration outputs/experiments/run_kv2bjsi5
python -m monitoring.verify outputs/experiments/run_kv2bjsi5
```

`python -m monitoring.check_live` çalışan servislerle yeni bir S2 eşik koşusu başlatır. Tohum 406, hedef hız 8'dir. Başka koşu başlatılmayan bir aralıkta çalıştırın. Grafana API yanıtları, başlangıç ve bitiş sayaçları, kabul örnekleri ve önceki koşunun elle seçimi denetlenir. Son çalışmanın özetleri `outputs/grafana/s2.jsonl` dosyasına yazılır.

Aşağıdaki isteğe bağlı kesinti testi proje ClickHouse servisini geçici durdurur. Başka gösterim sürerken çalıştırmayın.

```bash
python -m monitoring.verify outputs/experiments/run_kv2bjsi5 --outage
```

Chrome kuruluysa iki çözünürlükte ekran görüntüleri alınabilir. active komutu sırasında ayrı terminalde gerçek bir koşu sürmelidir.

```bash
python -m pip install --target outputs/browser-tools playwright==1.56.0
python monitoring/browser_test.py
python monitoring/browser_test.py active
```

Görüntüler ve sorgu hata listesi `outputs/grafana` altındadır. Dashboard kaynaklarını düzenledikten sonra `python monitoring/boards.py monitoring/dashboards` ile JSON dosyalarını yenileyin. Grafana yaklaşık 15 saniye içinde tekrar yükler. Harita üretimi için `python monitoring/map.py` kullanılır. Normal kapatma `docker compose stop` ile yapılır.

## 22 Aralık 2026 doğrulaması

Önceki S2 koşusunda (`24abb2924e7a4887938b3533b494614f`) 21 Aralık UTC zamanıyla 21:42:46.015'te 10 saniyeye ait 30 ham kayıt vardı. 21:42:47.977'de çalışan hız sorgusunda Spark sonucu yoktu. İlk sonuçlar 21:43:03.447'de yazıldı. Eski hız sorgusu ayrıca Windows ve Spark saatlerini birlikte kullanıyordu.

ClickHouse sorgu günlüğünde pencere, karar ve gecikme sorguları sırasıyla 21:43:40.090, 40.154 ve 40.171'de başladı. 40.229'da pencere sayısı 45'ten 48'e yükseldi. Ham kayıt sorgusu 40.785'te başladı. Yazım öncesi 160 saniye ve 480 ham kayıt, sonrasında 170 saniye ve 510 ham kayıt vardı. Bu sırada yeni koşu başlamadı. 10 saniye ve 30 kayıt daha eski bir ana aitti. Bağımsız sorgular ve önceki yanıtın ekranda kalması gözlemle uyumlu. Ekran görüntüsünün anı ve her sorgunun okuduğu kesin satırlar günlükten belirlenemiyor.

Yeni S2 eşik koşusunda (`14cc619da7924de295a1573b3d4c5583`) iki dashboard'dan 61 kez veri alındı. Her okumada tüm satırlar aynı koşuya aitti. Sistem ekranında pencere, karar ve kabul sayıları her örnekte eşitti. Daha önceki koşunun kimliğiyle seçimi ayrıca sınandı.

| Simülasyon sn | Ham | Pencere | Karar | Kabul | Kayıt / gerçek sn |
|---:|---:|---:|---:|---:|---|
| 10 | 30 | 0 | 0 | 0 | Spark bekleniyor |
| 20 | 60 | 3 | 3 | 3 | Ölçüm sürüyor |
| 200 | 600 | 57 | 57 | 57 | 12,2 |
| 1200 | 3600 | 360 | 360 | 360 | 14,3 |

Bağımsız ClickHouse sorgusunda ilk çıktı anı dışındaki 3590 örnek / 251,431 saniye = 14,278 kayıt/sn. Sekiz geçiş doğrulandı. Zaman aşımı ve geçersiz karar yoktu. 360 monoton ölçümde ortalama 2026,9 ms, P95 3922 ms idi. Farklı saatlere dayanan 183 negatif iletim ölçümü ayrı tutuldu. En düşük fark −24,642 ms idi.

12 eşleşmiş çiftin ortalama iyileşmesi beklemede %13,99, kuyrukta %13,66 ve CO₂ değerinde %7,52 oldu. Tek başına yapılan S2 kontrolü bu ortalamaya eklenmedi.
