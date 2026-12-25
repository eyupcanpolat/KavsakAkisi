# Kavşak Akışı

Berlin Rudower Chaussee üzerindeki üç bağlantılı kavşakta sabit zamanlı ve eşik tabanlı sinyal kontrolünü SUMO ve Python/TraCI ile inceliyoruz. Yol geometrisi OSM kaynaklı, trafik talebi sentetiktir.

| Kod | Bağlantı |
| --- | --- |
| K1 | Newtonstraße / Gottfried-Leibniz-Straße |
| K2 | Groß-Berliner Damm |
| K3 | Am Studio |

[Temiz kurulum, manuel çalıştırma ve teslim içeriği](docs/teslim.md) · [Akademik final raporu (PDF)](docs/akademik-final-raporu.pdf) · [Düzenlenebilir rapor (DOCX)](docs/akademik-final-raporu.docx)

## Windows ve Git Bash

[Nihai eğitim, model seçimi ve 45 koşuluk deney](docs/final-experiment.md)

[Canlı 3B trafik izleyicisi](docs/viewer3d.md) · `python -m viewer3d --scenario S1 --control fixed`

İlk kurulum için Windows x64 üzerinde Python 3.11 yükleyip proje klasöründe aşağıdaki komutları çalıştırın. Deneyler Python 3.11.9 ile sınandı.

```bash
py -3.11 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Ortam hazırsa yalnızca etkinleştirin. VS Code'da proje içindeki .venv yorumlayıcısını seçebilirsiniz. F5 seçenekleri pilotu terminalde veya SUMO penceresinde çalıştırır.

```bash
source .venv/Scripts/activate
python pilot.py
python pilot.py --gui
python pilot.py --scenario S1 --seed 101
python pilot.py --scenario S1 --seed 101 --gui
python pilot.py --scenario S1 --seed 202
python pilot.py --scenario S2 --seed 101
python pilot.py --scenario S2 --seed 202
python pilot.py --scenario S2 --seed 303
python pilot.py --scenario S2 --seed 101 --gui
python -m unittest discover -s tests -v
```

Varsayılan tohum 101'dir. Pencereli koşuda SUMO otomatik başlar ve deney sonunda kapanır. TraCI bağlantısı kurulurken kısa bir yeniden deneme mesajı görülebilir.

## İsteğe bağlı MADQN

Üç bağımsız Double DQN ajanı mevcut TraCI ölçümlerinden ve güvenli 90 saniyelik sinyal planlarından yararlanır. Bu modül doğrudan SUMO ile çalışır. Eski komutlar PyTorch gerektirmez. [Kurulum, gözlemler, ödül ve doğrulama](docs/madqn.md).

```bash
source .venv/Scripts/activate
python -m pip install -r requirements-rl.txt
python -m rl.train --episodes 12 --device cpu --output outputs/rl/deneme
python pilot.py --control madqn --scenario S2 --seed 511 --model outputs/rl/deneme/last.pt --gui --speed 10
python experiments.py --control fixed-madqn --seeds 511 --model outputs/rl/deneme/last.pt
```

### MADQN davranış deneyi

[50 bölümlük pilot ve teşhis yöntemi](docs/madqn-study.md) eski modeli, yeni modeli ve sabit referansları aynı girdilerle karşılaştırır. Altı yardımcı trafik profili `config/diagnostics` altında tutulur. Bunlar resmi S1–S3 senaryolarına eklenmez. Eğitim için `config/madqn50.json` kullanılır. Keşifsiz 511 ve 512 doğrulamasının [ayrıntılı sonuçları](docs/madqn-results.md) ayrı rapordadır.

### Ortak öğrenme ortamı ve 100 bölümlük pilot

[Deney protokolü ve teknik denetim](docs/madqn-protocol.md) · [Kavşaklar, checkpoint seçimi ve ölçümler](docs/madqn100.md). Kayıtlı modeller kendi gözlem sürümleriyle yüklenir. S1–S3 ile ek profiller ayrı değerlendirilir.

## Trafik izleme merkezi

[Canlı trafik](http://127.0.0.1:3301/d/ka-live/canli-trafik-merkezi?kiosk) · [Deney karşılaştırması](http://127.0.0.1:3301/d/ka-compare/deney-karsilastirmasi?kiosk) · [Sistem performansı](http://127.0.0.1:3301/d/ka-system/sistem-performansi?kiosk)

Aşağıdaki Compose komutları Kafka ve Spark ile birlikte ClickHouse, veri aktarıcısı, arşiv okuyucusu ve Grafana'yı başlatır. Yerel kullanıcı otomatik olarak salt okunur görüntüleyici olur. Dashboard ve veri kaynağı tanımları hazır gelir. [Kurulum, şema, testler, arşiv ve saat farkları](docs/monitoring.md).

## Kafka ve Spark ile canlı veri akışı

Yerel sabit koşu için Docker gerekmez. Windows üzerinde Linux konteynerleriyle çalışan Docker Desktop ve Python 3.11 ile proje kökünden başlatın. İlk derleme internet gerektirir.

```bash
source .venv/Scripts/activate
python -m pip install -r requirements-streaming.txt
docker compose config -q
docker compose up -d --build --wait --wait-timeout 180
docker compose ps -a
docker compose logs --tail 20 spark decision collector history
```

`topics` başarıyla sonlanır. Kafka, Spark ve bağımsız karar servisi çalışır. Eşik modunda Python Kafka bağlantısını otomatik kullanır. Servisler önceden başlatılmalıdır. Komutları ayrı ayrı kullanabilirsiniz.

```bash
python pilot.py --scenario S1
python pilot.py --scenario S1 --kafka
python pilot.py --scenario S2 --control threshold --seed 101
python pilot.py --scenario S3 --control threshold --gui --speed 10
docker compose --profile simulation build simulation
docker compose run --rm simulation --scenario S1 --seed 101 --kafka
```

`--speed` gerçek saniye başına hedef simülasyon saniyesidir. Pencere beklemesi nedeniyle hedefin altında kalınabilir. Senkron çalışma gerçek zaman garantisi vermez.

## Eşik tabanlı kontrol

[18 koşunun sonuçları ve gerçek karar örneği](docs/evaluation.md) · [Kontrol mantığı, sinyal planları ve deneyler](docs/control.md) · [Akış, mesajlar ve doğrulama](docs/streaming.md)

```bash
python experiments.py --control fixed
python experiments.py --control threshold
python experiments.py --control both --seeds 101
python experiments.py --control both
python -m unittest discover -s tests -v
```

`both` aynı talep ve rota ile iki yöntemi Kafka üzerinden çalıştırır. İlk tohumun ardından en fazla altı senaryo ve tohum çifti ayrı süreçlerde ilerler. `runs.csv`, `manifest.json`, senaryo ve tohum bazında CSV ile `report.md` üretir. Aşağıdaki komutlarda örnek klasörü çıktı yoluyla değiştirin. Kafka verisi saklanırken doğrulayın.

```bash
python -m control.integration outputs/experiments/run_...
python -m monitoring.verify outputs/experiments/run_...
python -m control.results outputs/experiments/run_...
python -m streaming.verify outputs/S1/seed_101/run_...
python -m streaming.integration
```

Aşağıdaki genişletilmiş test proje servislerini geçici olarak durdurur. Devam eden deney varken çalıştırmayın. `docker compose stop` kalıcı veriyi korur.

```bash
python -m control.outage
python -m control.side_test
python -m streaming.integration --restart --outage
docker compose stop
docker compose up -d --wait --wait-timeout 180
```

## Pilot ve S1

`config/pilot.json` ağ yolunu, sinyal kimliklerini, görünümü ve varsayılan tohumu içerir. Parametresiz pilot 300 saniye çalışır. `examples/pilot.rou.xml` içindeki akışları ve yeşil izciyi kullanır. İzci zamanı giriş şeridinde ilk görüldüğü saniyedir. Pilot eski davranışını korur ve `outputs/junctions.csv` ile `outputs/trips.xml` dosyalarını yeniler.

S1 için `scenario.py` aynı XML'den yalnızca rota tanımlarını okur. `config/scenarios/S1.json` talep süresini, boşalma süresini ve saatlik hacimleri belirler. Aynı rotalarla farklı bir talep tanımlamak için bu dizine aynı yapıda bir JSON eklenebilir. Dosya adı uzantısız olarak komut satırında seçilir.

| Rota | Araç/saat | 900 saniyede araç |
| --- | ---: | ---: |
| giden | 280 | 70 |
| donen | 280 | 70 |
| newton | 80 | 20 |
| damm | 80 | 20 |
| studio | 80 | 20 |

Ana yol toplam talebin %70'ini taşır. Kalan %30 üç yan girişe eşit dağılır. Her rota için saatlik hacim × talep saniyesi / 3600 en yakın tam sayıya yuvarlanır. Tohumlu örnekleme her rotada 0–899 arasından tekrarsız kalkış saniyeleri seçer. Farklı rotalar aynı saniyede araç gönderebilir. Böylece hacimler sabit kalırken geliş aralıkları değişir. SUMO girişte yer bulamayan aracı geciktirebilir. Son 300 saniyede yeni kalkış planlanmaz.

`pilot.py` üç sinyalin ağdaki faz sırasını, durumlarını ve sürelerini alıp statik `fixed` planını etkinleştirir. Her çevrim 90 saniyedir.

## S2 yüksek yoğunluk deneyi

`config/scenarios/S2.json` S1 ile aynı temel talebi, ağı, sinyal planını ve süreyi kullanır. Sadece giden yönde geçici bir artış uygulanır. Aralıkların başlangıcı dahil, bitişi hariçtir.

| Saniye | Dönem | Giden hedefi (araç/saat) | Dönen | Her yan giriş |
| --- | --- | ---: | ---: | ---: |
| 0–270 | Normal | 280 | 280 | 80 |
| 270–630 | Yoğunluk | 840 | 280 | 80 |
| 630–900 | Toparlanma | 280 | 280 | 80 |
| 900–1200 | Boşalma | 0 | 0 | 0 |

`increases` isteğe bağlı bir listedir. Her kayıtta `start`, `end` ve artan rotaların yeni saatlik hedeflerini içeren `vehicles_per_hour` bulunur. Aralıklar sıralı, çakışmasız ve talep süresi içinde olmalı. Saatlik hedefin üst sınırı, rota başına saniyede bir kalkış nedeniyle 3600'dür.

Önce S1'in 200 aracına kimlikleri atanır. Ayrı bir rastgele sayı üreteci tohum, rota ve aralık bilgisiyle başlatılır. Giden rotasının boş kalkış saniyelerine (840 − 280) × 360 / 3600 = 56 araç eklenir. Böylece S1 araçlarının kimlikleri, rotaları ve planlanan kalkışları değişmez. Trafik etkileşimi nedeniyle gerçek giriş ve varış zamanları değişebilir.

840 araç/saat nominal hedeftir. S1 kalkışları 900 saniyenin tamamından örneklendiği için yoğunluk aralığındaki temel araç sayısı tohuma bağlıdır. 101, 202 ve 303 için bu aralıkta S1'de sırasıyla 29, 25 ve 22 giden araç planlandı. S2'de aynı sayılar 85, 81 ve 78 oldu.

### Eşleştirilmiş deney sonuçları

Her iki senaryoyu aynı üç tohumla çalıştırmak için Git Bash'te şu döngüyü kullanın.

```bash
for seed in 101 202 303; do
  python pilot.py --scenario S1 --seed "$seed"
  python pilot.py --scenario S2 --seed "$seed"
done
```

| Senaryo | Tohum | Planlanan / giren / varan | Bekleme (sn/araç) | Seyahat (sn/araç) | Son varış (sn) | En uzun kalkış gecikmesi (sn) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S1 | 101 | 200 / 200 / 200 | 60,29 | 118,97 | 1014 | 11 |
| S2 | 101 | 256 / 256 / 256 | 72,97 | 138,44 | 1014 | 12 |
| S1 | 202 | 200 / 200 / 200 | 62,56 | 121,50 | 1013 | 32 |
| S2 | 202 | 256 / 256 / 256 | 73,32 | 138,78 | 1015 | 32 |
| S1 | 303 | 200 / 200 / 200 | 62,73 | 121,74 | 1016 | 52 |
| S2 | 303 | 256 / 256 / 256 | 69,79 | 133,40 | 1017 | 52 |

Altı deneyde de teleport ve tamamlanmayan yolculuk sayısı sıfırdı. İlk 270 saniyede her eşleşmenin kavşak ölçümleri aynıydı. Aşağıdaki hücrelerde S1 → S2 sırası kullanıldı.

| Dönem | Kavşak başına ortalama duran araç | Hız (m/s) | Doluluk (%) | Anlık toplam bekleme (sn/kavşak) |
| --- | ---: | ---: | ---: | ---: |
| 0–270 | 3,61 → 3,61 | 2,32 → 2,32 | 7,73 → 7,73 | 83,26 → 83,26 |
| 270–630 | 4,58 → 8,31 | 2,28 → 2,08 | 10,32 → 17,39 | 111,51 → 202,20 |
| 630–900 | 4,55 → 6,95 | 2,28 → 1,94 | 10,40 → 15,82 | 111,72 → 191,35 |
| 810–900 (son çevrim) | 4,19 → 4,31 | 2,34 → 2,45 | 9,53 → 10,11 | 104,07 → 110,31 |

Bir saniyelik adımların sonundaki kayıtlar kullanılır. Örneğin 270–630 aralığı CSV'de 271–630 satır zamanlarına karşılık gelir. Hız, her koşuda araç sayısıyla ağırlıklandırılır. Diğer kavşak ölçümleri satır ortalamasıdır. Üç tohumun sonuçları eşit ağırlıkla birleştirilir. Göreli değişim 100 × (S2 − S1) / S1 olarak hesaplanır. S1 sıfırsa yüzde tanımsızdır. Boşalma dönemi kavşak ortalamalarına katılmaz. Yolculuk ölçümleri tüm tamamlanan araçları kapsar.

Yoğunluk döneminde ortalama duran araç sayısı %81,2 arttı ve hız %8,7 düştü. En büyük mutlak artış K3'te görüldü (7,37 → 12,25). Bu nedenle 840 hedefi korundu. Toparlanma döneminin tamamında hız düşük kaldı. Son çevrimde ortalama duran araç sayısı S1'e yaklaştı. Üç tohumla yapılan bu karşılaştırma sentetik bir yük deneyiyle sınırlıdır.

## S3 geçici şerit kapanması

Bir yol çalışmasının etkisini incelemek için K2'den K3'e giden Rudower Chaussee kesiminde otomobil girişini bir şeritle sınırlıyoruz. Ağ, sinyal programları ve başlangıç koşulları S1 ile aynıdır. Aynı tohumda 200 aracın kimlikleri, özellikleri, rotaları ve planlanan kalkışları korunur. Olay sentetiktir.

`config/scenarios/S3.json` S1'in temel talebi ve sürelerine şu alanı ekler.

```json
"incident": {
  "type": "lane_closure",
  "lane": "143308552#1_1",
  "start": 270,
  "end": 630
}
```

| Saniye | Durum |
| --- | --- |
| 0–270 | Normal trafik |
| 270–630 | K3 yaklaşımında sağ otomobil şeridine yeni otomobil girişi kapalı |
| 630–900 | İlk izinler geri yüklenir, normal talep sürer |
| 900–1200 | Yeni kalkış planlanmaz, ağ boşalır |

### Yol kesimi ve uygulama

SUMO ağında incelenen ana yaklaşım kesimlerinde `_0` yaya şerididir. `_1` ve `_2` otomobillere açıktır. Şerit kimliği edge kimliğine bu son ekler eklenerek oluşur.

| Yaklaşım | Edge | Uzunluk | Düz devam edilen edge |
| --- | --- | ---: | --- |
| K1 giden | 143308542#8 | 131,86 m | 143308542#11 |
| K2 giden | 143308542#16 | 23,60 m | 143308552#1 |
| K3 giden | 143308552#1 | 81,57 m | 143308549#1 |
| K3 dönen | 81639675#1 | 24,63 m | 670062909#1 |
| K2 dönen | 670062908#1 | 60,91 m | 670062907#1 |
| K1 dönen | 670062907#6 | 93,99 m | 143308546#3 |

K3 yaklaşımı, K2 giden yaklaşımından daha uzun ve iki otomobil şeridinden de düz devam edilebiliyor. K2'den gelen araçlar kapanmadan önce açık şeride yönelmek zorunda. Damm rotası yalnızca `143308552#1_2` şeridine bağlandığı için bu şerit açık tutulur.

`incident.py` olay başlangıcında TraCI `lane.setDisallowed` ile özgün yasaklı sınıflara `passenger` ekler. Olay sonunda kaydedilen ilk listeyi geri yükler. İki değişiklik de `lane.getDisallowed` ile doğrulanır. İlgili araçların şerit tercihleri `vehicle.updateBestLanes` ile güncellenir. Şeritteki araçlar SUMO hareket modeliyle çıkar. Hız sınırı, yol ağı dosyası ve rotalar değiştirilmez. Bu deney otomobillerle sınırlıdır, diğer araç sınıflarının tamamını kapatmaz.

Olaylar adım başında uygulanır. 270. saniyedeki kararın ilk ölçümü 271. saniyededir. SUMO-GUI turuncu çizgiyi şeridin gerçek geometrisi üzerine ekler ve 630. saniyede kaldırır. Terminal iki geçişi de bildirir.

```bash
python pilot.py --scenario S3 --seed 101
python pilot.py --scenario S3 --seed 202
python pilot.py --scenario S3 --seed 303
python pilot.py --scenario S3 --seed 101 --gui
python pilot.py --replay "outputs/S3/seed_101/run_..."
```

Replay için son komutta gerçek deney klasörünü kullanın. Kayıtlı olay, zamanları ve rota dosyası yeniden kullanılır.

### S3 doğrulaması

101, 202 ve 303 tohumlarının her birinde S1 ile S3 rota XML'leri ve ilk 270 saniyenin kavşak ve şerit kayıtları birebir eşleşti. Altı deneyin her birinde 200 araç girdi ve vardı. Teleport kaydedilmedi.

| Tohum | Kapanan şerit girişleri S1 → S3 | Açık şerit girişleri S1 → S3 | Kapanma anında içeride | İlk boş gözlem (sn) |
| --- | ---: | ---: | ---: | ---: |
| 101 | 21 → 0 | 26 → 45 | 1 | 273 |
| 202 | 22 → 0 | 25 → 41 | 3 | 283 |
| 303 | 18 → 0 | 22 → 40 | 5 | 290 |

Girişler 270–630 saniye aralığında ölçüldü. Her şeritte önceki saniyede görülmeyen araçlar sayılır. Şerit değişimi de giriş sayılır. İki örnek arasındaki çok kısa geçişler kaçabilir. İki şeridin toplamı tekil araç sayısı olarak yorumlanamaz.

| Dönem | Duran araç/kavşak S1 → S3 | Hız (m/s) S1 → S3 | Doluluk (%) S1 → S3 |
| --- | ---: | ---: | ---: |
| Normal | 3,61 → 3,61 | 2,32 → 2,32 | 7,73 → 7,73 |
| Kapanma | 4,58 → 5,00 | 2,28 → 2,06 | 10,32 → 11,25 |
| Toparlanma | 4,55 → 4,63 | 2,28 → 2,29 | 10,40 → 10,68 |
| Boşalma | 0,92 → 0,89 | 2,38 → 2,41 | 2,20 → 2,14 |

Kapanma sırasında K2'de duran araç ortalaması %30,4 arttı. K3'te %1,3 azaldı. İlk 900 saniyede koşu başına en yüksek duran araç sayısının ortalaması 18,67'den 17,67'ye düştü. Üç tohumda araç başına bekleme 61,86 ± 1,36 saniyeden 64,33 ± 1,14 saniyeye çıktı. Değerler ortalama ± örnek standart sapmadır. Üç tohumdan elde edilen farklar bu deney koşullarıyla sınırlıdır.

## Deney kayıtları

Her senaryo çalışması `outputs/S2/seed_101/run_.../` gibi ayrı bir dizin açar. `config.json` kullanılan ayarları, `routes.rou.xml` sıralı araç listesini ve rotaları saklar. Aynı rota dosyasını ve tohumu yeni bir koşuda kullanmak için terminalde yazılan klasörü aşağıdaki örnekteki değişkene atayın.

```bash
deney="outputs/S2/seed_101/run_..."
python pilot.py --replay "$deney"
```

Tekrar koşusu aynı üst dizinde yeni bir klasör açar. Karşılaştırmalarda aynı SUMO sürümünü ve ağı kullanın. `outputs/` mevcut .gitignore kapsamındadır.

### Ölçümler

`lanes.csv` başlangıçta otomobillere açık kontrollü şeritlerde her saniye araç sayısını, yeni görülen araç sayısını ve kimliklerini kaydeder. Kapanan şerit ölçüm kümesinde kalır. S3 için `events.csv` olay zamanını, türünü, edge ve şerit kimliğini, işlem yönünü, önceki, istenen ve okunan yasaklı sınıfları, komut başarısını ve doğrulama sonucunu içerir.

`summary.json` planlanan, ağa giren ve varan araçları gösterir. `not_departed` ağa giremeyen, `incomplete_after_departure` girip varamayan, `unfinished` bu iki grubun toplamıdır. `teleports` TraCI'nin bildirdiği teleport başlangıçlarının toplamıdır. `delayed` gecikmeli kalkış sayısıdır. Ortalama ve en yüksek kalkış gecikmesi giren araçlardan, ortalama bekleme ve seyahat süresi varan araçlardan alınır. Süreler saniyedir.

`junctions.csv` her saniye ve kavşak için bir satır içerir. S1'de 1.200 × 3 = 3.600 satır oluşur. Otomobillere açık kontrollü giriş şeritleri tekilleştirilir. TraCI şerit abonelikleriyle her adım sonunda ölçüm alınır.

| Alan | Anlamı |
| --- | --- |
| time_s | SUMO zamanı, saniye |
| junction, signal_id | Kısa kavşak kodu ve SUMO sinyal kimliği |
| plan, phase | Etkin program ve sıfırdan başlayan faz numarası |
| vehicles | Giriş şeritlerindeki anlık araç sayısı |
| halted | Hızı 0,1 m/s altında olan araç sayısı |
| mean_speed_m_s | Şerit ortalama hızlarının araç sayısıyla ağırlıklı ortalaması, m/s. Araç yoksa boş |
| waiting_s | Şeritlerdeki araçların mevcut kesintisiz bekleme sürelerinin toplamı, saniye. Ardışık satırları toplamak aynı beklemeyi tekrar sayar |
| occupancy_pct | Şerit doluluk oranlarının şerit uzunluğuyla ağırlıklı ortalaması × 100 |

`trips.xml` yolculuk süresini ve yolculuk boyunca toplam beklemeyi (waitingTime, saniye) içerir. Negatif arrival tamamlanmamış yolculuğu gösterir. Henüz ağa giremeyen araçları da hesaba katmak için tamamlanmayan sayı planlanan araç sayısından TraCI varışları çıkarılarak hesaplanır.

### Normal trafik kontrolü

İlk denemede ana yön başına 360, yan giriş başına 108 araç/saat ile K3'te en fazla 25 duran araç gözlendi. Tohum 101 ile 280 ve 80 değerlerine geçince bu tepe 19'a indi. Amaç tepe kuyruğunu azaltırken her kavşakta duruş ve çözülme gözlemlemekti.

İlk 900 saniyede tohum 101 için K1, K2 ve K3'te duran araç sayısı pozitiften sıfıra sırasıyla 10, 6 ve 9 kez indi. Tohum 202 için sayılar 8, 4 ve 7 oldu. İki koşuda da 200 araç tamamlandı. Bu ölçütler seçilen sentetik yükü değerlendirir. Sinyal önünde düşük hızlar görülebilir. Berlin'deki gerçek talep saha sayımlarıyla doğrulanmadı.

Testler pilot izcisini, varışları, faz sürelerini, iki ana yönün bağlantılarını, tohum ve dosya tekrarını, kuyruk çözülmesini ve araç bazında bir TraCI örneğini denetler.

## Toplu deney ve tekrar

Git Bash'te proje klasöründen aşağıdaki komutları kullanın. İlk deney komutu S1, S2 ve S3'ü 101, 202 ve 303 tohumlarıyla sırayla, GUI açmadan çalıştırır. Diğer ikisi seçim örnekleridir.

```bash
source .venv/Scripts/activate
python -m unittest discover -s tests -v
python experiments.py
python experiments.py --scenarios S1 S2 --seeds 101 202
python experiments.py --scenarios S3 --seeds 303 --control fixed
```

`--control fixed`, `--control threshold`, `--control madqn` ve eşli karşılaştırma için `--control both` veya `--control fixed-madqn` desteklenir. Her çağrı `outputs/experiments/run_.../` altında yeni bir dizin açar. Toplu deneydeki bireysel koşular da bu dizinin altındadır. Eski deneyler korunur.

| Dosya | İçerik |
| --- | --- |
| manifest.json | Deney kimliği, sürümler, ağ, parametreler, senaryolar, tohumlar, kontrol, göreli koşu yolları, durum ve SHA-256 özetleri |
| runs.csv | Senaryo, tohum ve kontrol başına bir satır, performans değerleri veya hata |
| summary.csv | Senaryo ve ölçüm başına beklenen ve geçerli sayı, ortalama, örnek standart sapma, minimum ve maksimum |
| comparison.csv | Aynı tohumdaki S1 eşleriyle ortalamalar, fark ve yüzde değişimi |
| junctions_summary.csv | Her koşu için K1, K2 ve K3 ölçümleri. scope=active talep aralığını, scope=period tek dönemi belirtir |
| periods.csv | Her koşunun dönem sınırları, varış sayısı, araç/sn, araç/sa ve kavşak ortalamaları |
| report.md | Koşul, performans, dönem, kavşak, karşılaştırma ve veri kalitesi tabloları |

Bir deneyi tekrarlamak için aynı sürümler ve ağla aynı komutu çalıştırın. `manifest.json` içindeki ağ, rota ve ayar özetlerini karşılaştırın. Tek koşuyu tekrarlamak için toplu deney klasörüne manifestteki `folder` yolunu ekleyip `python pilot.py --replay "tam/koşu/yolu"` kullanın. Bu komut bireysel çıktıları yeni bir kardeş dizine yazar. Toplu deneyde terminal ayrıntıları her koşunun `run.log` dosyasına yönlendirilir.

Bir koşu hata verirse diğer koşular sürer, hata manifest ve raporda yer alır ve komut sıfırdan farklı kodla biter. Özetler yalnız başarılı koşuların mevcut değerlerini kullanır. Her tohum eşit ağırlıktadır. Örnek standart sapma için kare sapmalar toplamı n−1'e bölünüp karekökü alınır. n < 2 ise sapma boş bırakılır. Karşılaştırma aynı ölçüm için iki tarafta da geçerli olan tohumlarla yapılır. Fark = senaryo ortalaması − S1 ortalaması. Yüzde = 100 × fark / S1 ortalaması. Sıfır referansta yüzde boş bırakılır. S1 veya ortak tohum yoksa karşılaştırma satırı oluşturulmaz. Yuvarlama yalnız rapor gösteriminde yapılır.

## Performans ölçümlerinin kapsamı

S1–S3 ve bunların tekrarları için `metrics.py` aşağıdaki değerleri `summary.json` içine yazar. Kısa pilot eski çıktı düzenini kullanır. [SUMO TripInfo](https://sumo.dlr.de/docs/Simulation/Output/TripInfo.html), [TraCI şerit ölçümleri](https://sumo.dlr.de/docs/TraCI/Lane_Value_Retrieval.html) ve [emisyon çıktısı](https://sumo.dlr.de/docs/Simulation/Output/EmissionOutput.html) alanların kaynaklarıdır.

| Gösterge | Kaynak ve formül |
| --- | --- |
| Planlanan, giren, varan | Rota XML'indeki araç sayısı, TraCI adımlarındaki departed ve arrived sayılarının ayrı toplamları. Giren ve varan sayıları TripInfo ile kontrol edilir |
| Giremeyen, girip varamayan, tamamlanmayan | Planlanan − giren, giren − varan, planlanan − varan (araç) |
| Tamamlanma | 100 × varan / planlanan (%) |
| Bekleme, seyahat, zaman kaybı | Varış yapan araçların TripInfo waitingTime, duration ve timeLoss aritmetik ortalamaları (sn/araç). Bekleme 0,1 m/s ve altındaki trafik beklemesidir. Seyahat gerçek kalkıştan varışa geçen süredir. Zaman kaybı araç hız faktörünü içeren ideal hıza göre kayıptır. Planlı duraklamalar bekleme ve zaman kaybından hariçtir |
| Kalkış gecikmesi | Giren araçlarda gerçek − planlanan kalkış (departDelay, sn). Pozitif gecikme sayısı, tüm girişlerin ortalaması ve maksimumu |
| Teleport ve son varış | TraCI teleport başlangıç sayılarının toplamı ve tamamlanan yolculukların en büyük arrival değeri (sn) |
| Ortalama ve tepe kuyruk | junctions.csv halted değerlerinin aritmetik ortalaması ve maksimumu (araç/kavşak). Kuyruk için duran araç sayısı kullanılır |
| Hız, doluluk ve anlık bekleme | Σ(hız × araç sayısı) / Σaraç sayısı (m/s), şerit uzunluğuyla ağırlıklı kavşak doluluklarının satır ortalaması (%), waiting_s satır ortalaması (sn/kavşak). Araç yoksa hız tanımsızdır |
| Duruş | Hız ≥ 0,20 m/s olduğunda araç hareketli kabul edilir. Ardından hız ≤ 0,10 m/s olduğunda bir duruş sayılır. Ara değerlerde durum korunur. Toplam ve toplam / giren (duruş/araç) |
| Araç akışı | [a,b) aralığındaki TripInfo arrival sayısı / (b−a) (araç/sn). 3600 ile çarpımı araç/sa. Bu ölçüm araç varışlarını sayar, veri işleme kapasitesini ölçmez |
| CO₂ | Her giren aracın TripInfo emissions.CO2_abs değeri bir kez toplanır (mg). Toplam / 1000 gram, toplam / 1 000 000 kilogram. Gram / giren araç sayısı g/araç, toplam mg / toplam routeLength (m) g/km verir |

Kavşak göstergelerinde genel özet ilk 900 saniyeyi kapsar. Yolculuk göstergeleri simülasyonun tamamını kullanır. Akış için `active_*` ilk 900, `full_*` tüm 1200 saniyeyi gösterir. Dönem sınırları seçilen yapılandırmalardaki artış ve kapanma zamanlarından birleştirilir. S1 aynı zaman pencerelerinde referans olarak ölçülür. Tek başına S1'de olay sınırı bulunmadığından aktif ve boşalma dönemleri vardır. Örneğin [270,630) aralığına 270'teki varış girer, 630'daki sonraki döneme gider. Adım sonunda yazılan kavşak ölçümleri için 270 < time_s ≤ 630 kullanılır.

`emissions.xml` her adımın araç hızı, emisyon sınıfı ve CO₂ hızını (mg/sn) içerir. 1 sn adımlı hız örnekleri ile son arrivalSpeed kullanılır. Hareketsiz ilk örnek duruş sayılmaz. Araç yeniden hareket etmeden ikinci duruş oluşmaz. `stops.csv` geçiş sayısını SUMO waitingCount ile araç bazında karşılaştırır. `stop_mismatches` farklı sonuç veren araç sayısıdır. Hız örneklerinin yuvarlanması ve eşik çevresindeki titreşimler farklılık yaratabilir.

Saniyelik emisyon çıktısında varış hareketi eksik olabildiğinden toplamı SUMO'nun `--device.emissions.probability 1` ile tüm araçlara atanan cihazı verir. Cihaz adım süresini ve son hareketi hesaba katar. CO2_abs ikinci kez zamanla çarpılmaz ve saniyelik çıktı toplama eklenmez. Eksik cihaz verisi koşu hatasıdır. [Emisyon modeli](https://sumo.dlr.de/docs/Models/Emissions.html) her koşuda eclass alanından okunur. Bu kurulumda HBEFA4/PC_petrol_Euro-4 gözlendi. Emisyonlar saha ölçümü değil, model tahminidir.

## Yol ağı

[Eclipse SUMO 1.29.0](https://pypi.org/project/eclipse-sumo/1.29.0/) ile gelen `tools/game/DRT/osm.net.xml` kullanılır. XML başlığına göre ağ 26 Şubat 2019'da dönüştürülmüştür. Harita verisi [© OpenStreetMap katkıda bulunanları, ODbL](https://www.openstreetmap.org/copyright).

## QMIX ve MAPPO

[Ortak ortam, matematik, Git Bash komutları ve doğrulama](docs/team.md) yeni yöntemleri açıklar. PyTorch isteğe bağlıdır. `python -m rl.team_pilot` mevcut MADQN arşivlerini kullanan iki CPU pilotunu ve seçimi yürütür. `pilot.py` için `--control qmix` veya `--control mappo` ile `--model` gerekir. `experiments.py` eşleştirilmiş deneyler için `fixed-qmix` ve `fixed-mappo` seçeneklerini kabul eder. [Doğrulama durumu](docs/team-results.md) ölçülen sonuçları ve eksikleri listeler.
