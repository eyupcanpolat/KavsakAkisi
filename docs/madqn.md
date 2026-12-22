# Koridorda bağımsız Double DQN

Bu sayfa ilk 12 bölümlük pilotu ve eski checkpoint sözleşmesini anlatır. [İkinci pilotun gözlem, ödül ve doğrulama yöntemi](madqn-study.md) ayrı belgelenmiştir.

## Kurulum ve kullanım

Proje kökünde Git Bash ve mevcut Python 3.11 sanal ortamı kullanılır. Temel SUMO bağımlılıkları `requirements.txt` içindedir. Öğrenme dışında torch içe aktarılmaz. Aşağıdaki CUDA komutu bu makinede kullanılan sürümleri seçer. Yalnız CPU istenirse bunun yerine `python -m pip install -r requirements-rl.txt --extra-index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu` kullanılabilir.

```bash
source .venv/Scripts/activate
python -m pip install -r requirements-rl.txt --extra-index-url https://download.pytorch.org/whl/cu124 torch==2.6.0+cu124
python -m pip check
python -m unittest discover -s tests -v
python -m rl.train --device cpu --episodes 2 --output outputs/rl/ornek
python -m rl.train --device cpu --resume outputs/rl/ornek/last.pt --episodes 3 --output outputs/rl/devam
python -m rl.benchmark outputs/rl/devam/last.pt
```

`--episodes` hedef toplamdır. `--output` atlanırsa yeni klasör açılır. `--config config/madqn.json` başlangıç ayarlarını seçer. Devam ederken yapılandırma checkpoint içinden gelir. Aynı cihazda ve aynı yazılım sürümlerinde tekrarlayın. `--device cpu` tek hesaplama iş parçacığı kullanır. `cuda` açıkça GPU ister, `auto` CUDA olmadığında CPU seçer. SUMO her iki durumda da işlemcide çalışır.

```bash
MODEL=outputs/rl/pilot12/last.pt
python pilot.py --scenario S2 --control madqn --seed 511 --model "$MODEL" --gui --speed 10
python experiments.py --control madqn --seeds 511 --model "$MODEL"
python experiments.py --control fixed-madqn --scenarios S2 --seeds 511 --model "$MODEL"
```

Değerlendirme CPU'da keşifsizdir. Model yoksa çalışma durur. Yalnız güvenilen checkpoint dosyalarını kullanın. Eğitim ve değerlendirme doğrudan TraCI üzerinden çalışır. Bu modda Kafka yayın seçeneği kapalıdır. Mevcut eşik yönteminin Kafka ve Spark akışı aynen sürer. `fixed-madqn` sabit koşunun rota ve ayar dosyalarını tekrar kullanıp ağ, talep, olay, rota ve ayar özetlerini doğrular. Normal raporlar `metrics.py` üzerinden hesaplanır. Eski `both` sabit ve eşik çiftini ölçer. İki raporu karşılaştırırken aynı senaryo, tohum ve girdi özetlerini kullanın. Grafana'daki eşik özetleri eşik çiftleriyle sınırlı kalır. Arşiv okuyucusunun yeni MADQN sonuçlarını tanıması için eski Docker imajı kullanılıyorsa history servisi yeniden derlenmelidir.

## Ortam ve zaman

`rl.env.Corridor` aynı anda bir yerel TraCI bağlantısı kullanır. `reset(config, folder)` için `prepare_scenario` veya `replay` çıktısı gerekir. İlk 90 saniye tüm kavşaklar fixed çalışır. Dönüş değeri yerel gözlem sözlüğü ve bilgi sözlüğüdür. `step({K1: a1, K2: a2, K3: a3})` yeni gözlemleri, yerel ödülleri, doğal bitişi, süre sınırını ve bilgileri verir. Bilgilerde `masks`, `state`, `second` ve adım sonrası `team` bulunur. `close()` bağlantıyı ve açık ölçüm dosyalarını kapatır. Hatalı ölçüm veya sinyal doğrulaması bölümü durdurur.

Aksiyon 0 dengeli, 1 ana yol, 2 yan yol planıdır. Aktif planı seçmek koruma anlamına gelir. Maske yalnız karar sınırında, son değişimin üzerinden uygulama anında en az 90 saniye geçtiğinde değişime izin verir. Normal tam çevrimlerde üç plan da geçerlidir. Süre bitiminde hepsi kapalıdır. Aksiyonlar topluca doğrulanır. Mevcut [plan kuralları](control.md) değişmeden uygulanır. 90. saniyede seçilen plan 91. saniyede faz 0 ve geçen süre 1 iken doğrulanır. Ödül 91–180 arasındadır. Son seçim 1080, son ödül 1170. Kalan 30 saniyede son plan korunur ve trafik raporuna dahil edilir. Bölüm başına 12 deneyim vardır. Sabit ufuk süre sınırıyla biter. Trafik boşaldığında erken bitiş yoktur. Her iki bitiş bayrağı da hedefte gelecek değeri sıfırlar.

## Gözlem sırası

Her satır yalnız ilgili kavşaktan gelir. Sürekli değerler ölçeğe bölünür ve [−1, 1] aralığına kırpılır. Şeritler `config/streaming.json` yaklaşım eşlemesini kullanır. K3 kısa ters kesimi ters yöne dahildir. Şerit kapanmasında ölçüm kümesi korunur.

| İndeks | Ölçüm | Bölen |
|---|---|---|
| 0–2 | İleri, ters, yan kuyruk (araç) | 15 |
| 3–4 | Ana ve yan araç sayısı | 40, 20 |
| 5 | Araç başına anlık bekleme (sn) | 90 |
| 6 | Ortalama hız (m/sn) | 20 |
| 7 | Uzunluk ağırlıklı doluluk (%) | 100 |
| 8–9 | Faz indeksi ve geçen süre (sn) | 12, 30 |
| 10–12 | fixed, main, side göstergeleri | 1 |
| 13 | Son değişimden veya baştan geçen süre (sn) | 360 |
| 14 | Önceki karar anına göre araç sayısı farkı | 30 |

Boş yolda hız ve bekleme girdileri sıfırdır. İlk değişim başlangıçtaki boş ağdan hesaplanır. Eksik şerit aboneliği hata verir. Senaryo, olay takvimi, sonuçlar ve gelecek talep gözlemde yoktur. `global_state()` K1, K2, K3 gözlemlerini sırayla birleştirir. Ağlara yalnız kendi 15 değerleri gider.

## Ödül

Bir çevrimde Q ortalama duran araç sayısı, D durulan araç-saniye toplamının tüm araç-saniyeye oranı, F giriş şeritleri kümesinden ayrılan araç sayısı, C doğrulanan plan değişimi (0/1), S yan kuyruk kesintisiz 55 saniyeyi geçtikten sonra geçen saniyelerin çevrime oranıdır. D boş çevrimde sıfırdır. Her saniye duran bir araç en fazla bir araç-saniye ekler. Önceden birikmiş bekleme tekrar toplanmaz. F aynı kavşak içi şerit değişimlerini ve o saniye başlayan teleportları dışlar. Bu yerel çıkış göstergesi ağdaki nihai varış sayısından farklıdır. S yan kuyruk sürekliliğini ölçer. Tek bir aracın bekleme süresini izlemez.

`r_i = −Q/10 − 0,5 D + 0,4 F/30 − 0,05 C − 0,5 S`

`r_takım = (r_K1 + r_K2 + r_K3) / 3`

Katsayılar, Q, D, F ölçekleri ve yan kuyruk sınırı [yapılandırmada](../config/madqn.json) bulunur. Her ajan yalnız kendi ödülüyle öğrenir.

## Eğitim ve kayıtlar

Her ajan 15 → 64 → 64 → 3 ReLU ağı, ayrı hedef kopya, Adam (0,001), 4096 girişlik bellek ve ayrı rastgele sayı üreteci kullanır. Her adımda 16 örnek hazırsa bir güncelleme yapılır. Çevrimiçi ağ geçerli gelecek aksiyonlar arasında en yüksek değeri seçer. Hedef ağ bu aksiyonu değerler. Hedef `r + 0,95 Q_hedef(s', argmax_geçerli Q_çevrimiçi(s'))` olur. Bitişte hedef yalnız r'dir. Smooth L1 (Huber), gradyan norm sınırı 5, her 32 güncellemede tam hedef kopyası kullanılır. Keşif adım başına 1'den 0,99 çarpanıyla 0,05 tabanına iner.

Eğitim 411–418, doğrulama 511–512, ayrılmış nihai tohumlar 101, 202, 303. Senaryolar her tohumda S1, S2, S3 sırasıyla döner. Kısa pilot ilk dört eğitim tohumunu kullanır. Doğrulama ayrı komutla yapılır. Eğitim sırasında politika seçimi veya nihai tohum taraması yapılmaz.

- `last.pt` her bölümde atomik yenilenir. İki ağ, optimizer, replay, ajan RNG durumu, ilk ağırlıklar, epsilon, bölüm, yapılandırma ve geçmiş saklanır.
- `learning.csv` her bölüm ve kavşak için ortalama ödül, mevcut güncellemelerin ortalama kaybı, toplam güncelleme, ilk ağırlıklara L2 uzaklığı, aksiyon adetleri, trafik göstergeleri ve bölüm süresini verir. Isınma sırasında kayıp boştur.
- Eğitimde geçici SUMO dosyaları bölüm sonunda kaldırılır. `sumo.log` kalır. Değerlendirmede `madqn.csv` seçim, uygulama ve geri okuma zamanlarını, yerel ölçümleri ve ödülü içerir. Koruma durumunda uygulama saniyesi boştur. `policy.json` model özetini ve bölümünü içerir.

## 22 Aralık 2026 pilot kaydı

Python 3.11.9, SUMO 1.29.0, PyTorch 2.6.0+cu124, NumPy 1.26.4 ve CUDA 12.4 kullanıldı. İki bölümlük kontrol 14,62 sn sürdü. Ajan başına 9 güncelleme yapıldı. Kayıttan üçüncü bölüme devam edilince 21 güncelleme görüldü. Süreler dışında ilk üç bölümün CSV değerleri ayrı başlayan pilotla aynıydı.

12 bölümlük CPU pilotu 83,57 sn sürdü. Bu süre ilk bölümden son checkpoint ve CSV yazımına kadardır. Python açılışı ve kütüphane yükleme hariçtir. Ortalama 6,96 sn/bölüm. Aynı hız sürerse 100 bölüm yaklaşık 11 dk 36 sn, 300 bölüm 34 dk 49 sn alır. Uzun koşu yapılmadı. Bazı bölümler testlerle aynı anda çalıştı. Donanım yükü değişebilir.

| Ajan | Güncelleme | Başlangıçtan L2 farkı | Ortalama ödül | Güncelleme başına kayıp | Dengeli | Ana | Yan |
|---|---:|---:|---:|---:|---:|---:|---:|
| K1 | 129 | 1,6732 | −0,1634 | 0,02912 | 26 | 90 | 28 |
| K2 | 129 | 2,7467 | −0,6146 | 0,13533 | 49 | 56 | 39 |
| K3 | 129 | 2,5934 | −0,5896 | 0,12997 | 27 | 87 | 30 |

Ortalama takım ödülü −0,45587, son epsilon 0,23522. Aksiyon sayıları keşif dahil 144 seçimi kapsar. Her hedef ağ 4 kez eşitlendi. Pilot modeli `outputs/rl/pilot12/last.pt`, eğriler `outputs/rl/pilot12/learning.csv`. Model SHA-256 özeti `09abc2aca817501a789d62519d42cf286561f1a86da46d50423f375e9a0f0458`.

Tek ajan ve gerçek K1 replay verisiyle 20 ısınma, ardından 200 tekrar yapıldı. Son checkpoint ile CPU seçim 0,0978 ms ve güncelleme 4,4001 ms, RTX 3050 Ti seçim 0,9109 ms ve güncelleme 29,0338 ms. Ön kontrolde aynı sırayla 0,2217 / 3,8826 ve 2,001 / 23,5776 ms ölçüldü. Bunlar Python, küçük tensör aktarımı ve senkronizasyon dahil tek işlem süreleridir. GPU'da tam bölüm süresi ölçülmedi.

### Doğrulama tohumu 511

| Senaryo | Bekleme sn sabit → MADQN | Ortalama kuyruk sabit → MADQN | CO₂ kg sabit → MADQN |
|---|---:|---:|---:|
| S1 | 61,73 → 52,85 | 4,26 → 3,66 | 48,80 → 45,55 |
| S2 | 69,66 → 59,16 | 6,29 → 5,30 | 67,88 → 63,11 |
| S3 | 63,27 → 53,71 | 4,37 → 3,72 | 49,34 → 46,08 |

Altı koşuda teleport ve tamamlanmayan araç sayısı sıfırdı. Rapor `outputs/experiments/run_4c1s_73s/report.md` içindedir. S2 GUI ve başsız değerlendirmede karar CSV'si, kavşak CSV'si ve özet eşleşti. 49 mevcut ve 6 yeni test geçti.

**Sınırlama.** Doğrulamadaki 108 seçimin tamamı ana yol planıydı. Her kavşakta ilk seçimde bir değişim ve ardından 11 koruma görüldü. Bu tek tohumdaki farklar ana yol planının etkisiyle açıklanabilir. Duruma duyarlı kontrol, başka tohumlara genelleme ve eşik yöntemine üstünlük kanıtlanmadı. Nihai test tohumları bu modelin eğitiminde ve seçiminde kullanılmadı.
