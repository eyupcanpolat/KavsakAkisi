# Eşik tabanlı kapalı çevrim

## Veri ve zaman

SUMO → TraCI → Python üretici → traffic.raw → Spark Structured Streaming → traffic.metrics → decision → traffic.control → Python tüketici → TraCI → SUMO.

`pilot.py` tek TraCI bağlantısını yönetir. Her 10 adım sonunda üretici tüm teslimatları onaylatır. Tüketici daha koşu başlamadan her partition'ın son offset'ini alır. Her kavşaktan o pencere için geçerli bir karar bekler. Bir sonraki pencerenin ilk örneğine gerek yoktur. Son kısa pencerenin uzunluğunu toplam adım sayısı belirler. Son karardan sonra değişim yapılmaz.

`streaming/producer.py` gerçek programı her saniye okunan ölçüme ekler. Spark pencerenin son planını döndürür. `control/threshold.py` gözlemleri değerlendirir. `control/decision_service.py` ayrı Docker sürecidir. `control/controller.py` yalnız doğrulanmış komutları kabul eder. `control/signal_plans.py` programları uygular. Yeni politikalar bu gözlem ve uygulama sözleşmesini kullanabilir. Şu an yalnız threshold mesajları işlenir. CSV yalnız kayıt ve bağımsız doğrulamada kullanılır.

## Sinyaller

TraCI ile alınmış [programlar, durum dizileri ve kontrollü bağlantılar](../control/network.json) her indeks için giriş, çıkış ve iç şeridi içerir. Ağ programı 0, tip 3. Pilot ilk programdaki nominal sürelerden statik fixed üretir. Alternatifler aynı sıra ve dizileri kullanır. Yalnız aşağıdaki fazların süreleri değişir. Tüm değerler saniyedir.

| Kavşak | Değişen fazlar | fixed | main | side | Sınır |
|---|---|---|---|---|---|
| K1 | 0, 6 | 22, 22 | 28, 16 | 16, 28 | 16–28 |
| K2 | 3, 6, 9 | 15, 15, 15 | 17, 11, 17 | 13, 19, 13 | 11–19 |
| K3 | 0, 6 | 22, 22 | 28, 16 | 16, 28 | 16–28 |

- K1 bağlantı 0–4 ve 10–14 ana yol, 6–9 ve 16–19 Leibniz ve Newton hareketleridir. 5 ve 15 raylı geçişlere ayrılır. 20–26 yaya bağlantılarıdır.
- K2 bağlantı 3–6 ileri, 8–10 Damm, 11–14 ters yöndür. 0–2 ve 7 raylı, 15–25 yaya bağlantılarıdır. Ana yol planı iki yönü birlikte destekler.
- K3 bağlantı 6–9 ve 11–14 ana yol, 3–5 Studio, 2 ve 10 raylı, 15–21 yaya bağlantılarıdır. 0–1 kısa çıkış kesimi üç yeşil grubunda da açıktır.
- Her grup ana yeşil, motorlu araçlar için 5 saniye devam ve 3 saniye sarı içerir. K1 ve K3'te faz 3, K2'de faz 0 korunur. Ayrı tüm kırmızı faz yoktur. G ve g ile birlikte izin verilen dönüşler, yaya durumları ve sarı dizileri korunur. Ortak yeşilin süresi değiştiğinde yaya yeşili de değişebilir. Yaya talebi, saha güvenliği ve raylı trafik için bağımsız mühendislik doğrulaması yapılmadı.

90 saniyelik çevrimde her yaklaşım hizmet alır. Kurulumda programlar yüklenir ve fixed yeniden seçilir. Ağ ve bağlantılar kayıtla uyuşmazsa koşu durur. İlk doğal faz 0 örneği 91. saniyededir. Geçen 1 saniye düşülerek kalan süre bir kez ayarlanır. Aynı planda yazma yoktur. Program, faz, durum, nominal süre ve mutlak sonraki geçiş zamanı geri okunur. [SUMO program değiştirme](https://sumo.dlr.de/docs/TraCI/Change_Traffic_Lights_State.html) ve [TraCI geri okuma](https://sumo.dlr.de/docs/TraCI/Traffic_Lights_Value_Retrieval.html) açıklamalarına bakın.

## Göstergeler ve eşikler

[Kontrol ayarları](../config/control.json) ve [pencere ayarları](../config/streaming.json) değiştirilirse imajları yeniden derleyin. Değerlendirme tohumlarında parametre araması yapılmadı. Sabit S1, ayrı 407 tohumunda aktif 900 saniyenin araç görülen 543 yaklaşım penceresinde, kısa çıkış hariç, şerit başına kuyruk P75 ve P90 değerleri 1,5 ve 3,5 araçtı. Doluluk P75 %19,31 ve P95 %41,04, araç başına anlık bekleme P99 48,62 saniyeydi. Bu kontrol varsayımların ölçeğini sınar. Eşikler optimum iddiası taşımaz.

1. Yaklaşım başına kuyruk ölçeği, şerit başına 4 araç ile toplam şerit uzunluğunun 7,5 metreye bölümünden küçük olanıdır. 7,5 m araç ve boşluk varsayımıdır. Kısa girişlerde fiziksel depolama sınırı baskındır. S3 kapalı şeridi ölçüm kümesinde kalır.
2. Puan, ortalama kuyruğun bu ölçeğe oranı ile ortalama doluluğun %40'a oranından büyük olanıdır ve 1 ile sınırlıdır. İki birim doğrudan toplanmaz. Aynı araç birden fazla saniyede görülebilir.
3. LOW → MEDIUM girişi 0,35, çıkışı 0,22 altı. HIGH girişi 0,70, çıkışı 0,50 altı. Örneklemde puan medyanı 0,253 ve P75 0,54 idi. Uzun bir şeritte 2,8 duran araç veya %28 doluluk HIGH için yeterli. Daha düşük çıkış eşikleri sınırda salınımı azaltır.
4. Her yol grubunda en yüksek seviye alınır. Tek grup HIGH ise o grup önceliklidir. İkisi HIGH veya hiçbiri HIGH değilse dengeli plan seçilir. Araç gözlemi başına anlık bekleme 55 saniyeye ulaştığında en uzun bekleyen yaklaşım öncelik kazanır. Bu değer olağan kırmızı beklemelerinin çoğunu dışarıda bırakır. K3 main_reverse_exit doluluğu %60'a ulaştığında ek besleme önceliği verilmez ve fixed seçilir. Bu koruma yalnız gözlenen çıkışı kapsar.
5. Aynı aday için en az iki kesintisiz pencere gerekir. 20 saniye tek bir ölçüm sıçramasını eler. Eksik pencere seriyi sıfırlar. Geç ve yinelenen pencere sayılmaz. Asgari aralık bir tam çevrimdir. Servis değişimi geri gelen plandan izler. Tüketici son uygulama anından itibaren 90 saniyeyi ayrıca denetler. Her yeni geçerli karar öncekini geçersiz kılar. Değişim isteği en geç sonraki pencere yanıtına kadar bekler. İstek sayısı uygulama sayısından yüksek olabilir.

## Mesaj ve arızalar

Anahtar `run_id:junction_id`. JSON sürümü 1. `decision_id` kaynak metric_id ve threshold ekinden oluşur. run_id, scenario, seed, junction_id, control_method koşuyu tanımlar. source_metric_id ve source_window_start_s/end_s kaynağı belirtir. current_plan, requested_plan, traffic_level, decision_type, reason, candidate, consecutive, levels, scores, approaches kararın gerekçesini taşır. Türler KEEP_CURRENT, WAIT_HYSTERESIS, WAIT_MIN_INTERVAL, CHANGE_PLAN ve PREVENT_STARVATION. İlk üçü mevcut planı korur.

Karar servisinin düzenleme ve sona erme damgaları arasındaki süre en çok `ttl_s` (30 saniye) olabilir. Tüketici tazeliği, etkin koşu ve pencere kimliği ile kendi monotonik saati üzerinden denetler. Kafka teslimat onayından sonra `timeout_s` (45 saniye) içinde her kavşaktan bir geçerli karar gelmelidir. Yabancı koşu, yanlış pencere, tekrar ve geçersiz kararlar reddedilir. Süre dolarsa bekleyen istekler iptal edilir ve koşu başarısız kapanır. Kabulden sonra güvenli plan değişimini simülasyon saati belirler. Bağlantı, program veya geri okuma hatası da koşuyu durdurur. Servis 900 saniye etkinlik görmeyen durumu siler. Yeniden başlatma sonrası önceki seri kaybolabilir. Kafka teslimatı ve offset kaydı atomik değildir.

Tek karar servisi tüm metrics partition'larını devralınca sağlıklı kabul edilir. Kapanırken Kafka grubundan ayrılır. Zorla sonlandırma durumunda oturum zaman aşımı 10 saniyedir.

Boşta olan proje kümesinde `python -m control.outage` yalnız decision servisini durdurur, 8 saniyelik test sınırıyla zaman aşımını ve sıfır değişimi denetler. Ardından servisi geri açar. `python -m control.side_test` ayrı 409 tohumuyla yan yoldan talep üretir ve 113. saniyede biten kısa pencereyi doğrular.

## Kayıtlar ve komutlar

[Başlatma ve deney komutları](../README.md#eşik-tabanlı-kontrol). Tek yöntemli deneyler mevcut dönem raporlarını üretir. both ile her çiftte replay aynı rota XML ve config dosyalarını kopyalar. Ağ, rota, yapılandırma, talep ve olay SHA-256 değerleri karşılaştırılır. Planlanan kalkışlar aynıdır. SUMO fiili girişleri trafiğe göre geciktirebilir.

- decisions.csv kabul edilen kararları ve son durumlarını, control_actions.csv değişim isteklerini, rejected.csv reddedilen offset'leri içerir. Diğer paralel koşuların yanıtları da reddedilir. control.json kavşak başına değişimleri, aktif süreleri ve hata sayılarını verir.
- latency.csv UTC aşamalarından hesaplanır. processing_ms son üretimden Spark sonucuna, decision_ms oradan karara, delivery_ms karardan alıma, total_ms son üretimden kabule, from_first_ms ilk üretimden kabule kadardır. application_ms son üretimden yazmaya, verification_ms yazmadan doğrulamaya, verified_total_ms son üretimden geri okumaya kadardır. safe_wait_s simülasyon saniyesidir. Aynı makinede Docker sanal saati de kayabilir. Negatif iletim farklarını sıfıra yuvarlamayın.
- control_report.md ortalama ve en yakın üst sıra P50, P95, P99 değerlerini gerçekleşen değişimlere göre ayırır. Akış süresi üretici oturumunu kapsar. SUMO başlatma ve son XML rapor işlemleri akış süresinin dışındadır. Yeni koşularda run_elapsed_s bunları da içerir. İlk 18 koşuda yalnız akış süresi ölçüldü. Bu ölçümler araçların trafikte beklemesinden bağımsızdır.
- `python -m control.integration outputs/experiments/run_...` gerçek broker üzerinde ham kayıtları ve Spark sonuçlarını tekrar okuyup CSV, yaklaşım formülleri, kararlar ve plan geçişleriyle eşleştirir. integration.json ve uygulama varsa decision_example.json üretir. Veri saklama süresi dolmadan çalıştırın.
