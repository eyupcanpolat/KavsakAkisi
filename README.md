# Kavşak Akışı

Berlin Rudower Chaussee üzerindeki üç bağlantılı kavşakta sabit zamanlı sinyal kontrolünü SUMO ve Python/TraCI ile inceliyoruz. Yol geometrisi OSM kaynaklı, trafik talebi sentetiktir.

| Kod | Bağlantı |
| --- | --- |
| K1 | Newtonstraße / Gottfried-Leibniz-Straße |
| K2 | Groß-Berliner Damm |
| K3 | Am Studio |

## Windows ve Git Bash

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

## Deney kayıtları

Her S1 veya S2 çalışması `outputs/S2/seed_101/run_.../` gibi ayrı bir dizin açar. `config.json` kullanılan ayarları, `routes.rou.xml` sıralı araç listesini ve rotaları saklar. Aynı rota dosyasını ve tohumu yeni bir koşuda kullanmak için terminalde yazılan klasörü aşağıdaki örnekteki değişkene atayın.

```bash
deney="outputs/S2/seed_101/run_..."
python pilot.py --replay "$deney"
```

Tekrar koşusu aynı üst dizinde yeni bir klasör açar. Karşılaştırmalarda aynı SUMO sürümünü ve ağı kullanın. `outputs/` mevcut .gitignore kapsamındadır.

### Ölçümler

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

## Yol ağı

[Eclipse SUMO 1.29.0](https://pypi.org/project/eclipse-sumo/1.29.0/) ile gelen `tools/game/DRT/osm.net.xml` kullanılır. XML başlığına göre ağ 26 Şubat 2019'da dönüştürülmüştür. Harita verisi [© OpenStreetMap katkıda bulunanları, ODbL](https://www.openstreetmap.org/copyright).
