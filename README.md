# Kavşak Akışı

Berlin'de Rudower Chaussee üzerindeki üç kavşakta ışık süreleri ve araç kuyrukları arasındaki ilişkiyi inceliyoruz. İlk sürüm bir **sabit zamanlı SUMO deneyi**. Gerçek yol geometrisi üzerinde tanımladığımız örnek trafik çalışır. Bu araç sayıları Berlin'de yapılmış bir trafik sayımı değildir.

| Kod | Rudower Chaussee üzerindeki bağlantı |
| --- | --- |
| K1 | Newtonstraße / Gottfried-Leibniz-Straße |
| K2 | Groß-Berliner Damm |
| K3 | Am Studio |

## Kurulum

Windows x64, Git Bash ve Python 3.12 ile proje klasöründen:

```bash
py -3.12 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python pilot.py
```

İlk kurulumda SUMO dahil paketler internetten indirilir. Sonraki oturumlarda yalnızca sanal ortamı etkinleştirip çalıştırmak yeterli. Python 3.12 kullanıyorsan ve `py` komutu yoksa ilk satırı `python -m venv .venv` olarak çalıştırabilirsin. Linux'ta `python3 -m venv .venv` ve `source .venv/bin/activate` kullan.

VS Code'da proje klasörünü aç. Microsoft Python ve Python Debugger eklentilerini kur. Ctrl+Shift+P → Python: Select Interpreter ile bu klasörün içindeki `.venv` ortamını seç. F5 menüsünde terminal ve SUMO penceresi için iki seçenek var.

```bash
python pilot.py --gui
python -m unittest discover -s tests -v
```

Pencereli çalışmada araçlar akarken 300 simülasyon saniyesi sonunda pencere kapanır. Bağlantı kurulurken bir kez `Retrying in 1 seconds` yazması olağandır. Terminalde sayılar ilerlemiyorsa son hata satırını kontrol et.

## Ölçüm

- `config/pilot.json`: Üç ışığın SUMO kimlikleri, süre, tohum ve ekrana yazma aralığı.
- `examples/pilot.rou.xml`: Ana yolun iki yönü, üç yan yol girişi ve yeşil renkli izci aracın rotası.
- `pilot.py`: Ağdaki özgün planlar talebe duyarlı. Seçili üç programın faz sırasını ve varsayılan sürelerini alıp her biri için sabit süreli bir program tanımlıyoruz. TraCI her saniye etkin planı, fazı ve araç sayılarını okuyor.
- `tests/test_pilot.py`: SUMO'yu çalıştırıp izcinin giriş şeritlerinde K1, K2, K3 sırasıyla görüldüğünü, varışını ve iki tam sinyal çevriminde sürelerin değişmediğini kontrol ediyor.

Her çalıştırmada `outputs/junctions.csv` ve `outputs/trips.xml` yenilenir. İlkinde saniye ve kavşak başına bir satır bulunur. 300 saniye × 3 kavşak = 900 veri satırı. `halted`, aynı şeridi iki kez saymadan, seçilen giriş şeritlerinde duran araçların anlık sayısıdır. Kuyruğun metre cinsinden uzunluğu değildir. İzci zamanı ise kavşağın giriş şeridinde ilk görüldüğü saniyedir, ışığı geçtiği an değildir.

İkinci dosyada her yolculuğun süresi, beklemesi ve duruşları yer alır. Simülasyon bittiğinde henüz varmamış araçlar da yazıldığı için varış zamanı negatif olanları bitmiş yolculuklara katma.

## Veri kaynağı ve kapsam

Yol ağı [Eclipse SUMO 1.29.0](https://pypi.org/project/eclipse-sumo/1.29.0/) ile gelen `tools/game/DRT/osm.net.xml` dosyasından okunur. Ağın XML başlığına göre OSM verisinden 26 Şubat 2019'da dönüştürülmüştür. Güncel saha koşulları yerine sürümü sabit bir pilot ağ kullanıyoruz. Harita verisi: [© OpenStreetMap katkıda bulunanları, ODbL](https://www.openstreetmap.org/copyright). Proje kendi rota ve araçlarını tanımlar, paketin örnek oyununu çalıştırmaz.

Bu ilk denemede ölçüm doğrudan TraCI üzerinden alınır. Üç senaryonun kurulması, Kafka ve Spark üzerinden akış, ayrı eşik servisi, ClickHouse, Grafana, Compose ve tekrarlı karşılaştırmalar sonraki aşamalardır.
