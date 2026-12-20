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

## Deney kayıtları

Her S1 çalışması `outputs/S1/seed_101/run_.../` gibi ayrı bir dizin açar. `config.json` kullanılan ayarları, `routes.rou.xml` sıralı araç listesini ve rotaları saklar. Aynı rota dosyasını ve tohumu yeni bir koşuda kullanmak için terminalde yazılan klasörü aşağıdaki örnekteki değişkene atayın.

```bash
deney="outputs/S1/seed_101/run_..."
python pilot.py --replay "$deney"
```

Tekrar koşusu aynı üst dizinde yeni bir klasör açar. Karşılaştırmalarda aynı SUMO sürümünü ve ağı kullanın. `outputs/` mevcut .gitignore kapsamındadır.

### Ölçümler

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
