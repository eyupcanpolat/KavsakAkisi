# Canlı 3B trafik izleyicisi

Git Bash'te proje kökünden çalıştırın. Terminalde yazan [yerel izleyiciyi](http://127.0.0.1:8765/) WebGL 2 destekleyen bir tarayıcıda açın. Varsayılan hız gerçek saniyede iki simülasyon saniyesidir. Klavye ile kamera düğmelerine gidilebilir. Fareyle sürükleyerek döndürün, tekerlekle yakınlaştırın ve sağ tuşla kaydırın.

```bash
source .venv/Scripts/activate
python -m viewer3d --scenario S1 --control fixed
```

`--scenario` için S1, S2 veya S3 seçilebilir. Aşağıdaki satırlar alternatif çalıştırmalardır. Threshold için mevcut Kafka, Spark ve karar servisleri çalışmalıdır. Öğrenilmiş yöntemler varsayılan olarak `outputs/experiments/final-v1/selection.json` içindeki ağırlıkları SHA-256 doğrulamasıyla açar. Başka bir seçim kaydı için `--selection`, tek bir ağırlık dosyası için `--model` kullanılabilir.

```bash
python -m viewer3d --scenario S2 --control threshold
python -m viewer3d --scenario S3 --control madqn
python -m viewer3d --scenario S3 --control qmix
python -m viewer3d --scenario S3 --control mappo
```

`--gui` aynı koşuyu SUMO-GUI'de de açar. `--speed 4` ile sunumu hızlandırabilir, `--port 8766` ile bağlantı noktasını değiştirebilirsiniz. Threshold gerçek kararları beklerken hız hedefinin altına inebilir. Simülasyon sonunda son kare açık kalır. İzleyiciyi durdurmak için terminalde Ctrl+C kullanın. Tarayıcı kapanırsa simülasyon devam eder. Çıktılar `outputs/viewer3d/` altında ayrı koşu klasörlerindedir.

## Sahne ve veri

- Yol, şerit merkezi, şerit genişliği, kavşak ve sinyal bağlantıları SUMO'nun mevcut Berlin Adlershof ağından gelir. Harita verisi [© OpenStreetMap katkıda bulunanları](https://www.openstreetmap.org/copyright).
- Binalar, pencereler, ağaçlar ve sokak lambaları sahne için üretilen dekoratif geometridir. Bina ve ağaç yerleşimi, şerit ve kavşak çevresinde boşluk kontrolü kullanır. Kaldırım yerleşimi ağdaki yaya şeritlerini izler.
- Araç kimliği, konumu, açısı, boyutları ve hızı TraCI'den gelir. Tarayıcı aynı araca ait ardışık konumlar arasında interpolasyon yapar. K1–K3 kuyrukları yaklaşım şeritlerindeki duran araçları sayar. Ortalama hız, hız örneği bulunan aktif araçların ortalamasıdır. S3 kapatma şeridi, TraCI izin değişimi doğrulandıktan sonra işaretlenir.
- Yerel HTTP sunucusu yalnızca `127.0.0.1` üzerinde son anlık görüntüyü sunar. Tarayıcı istekleri, JSON kodlama ve üç boyutlu çizim simülasyon döngüsünden bağımsızdır. Operatör komutu gönderen uç nokta yoktur.
- Orta ve düşük kalite aynı telemetriyi kullanır. Düşük kalite render çözünürlüğünü düşürür ve sokak lambası ışık lekelerini kapatır. FPS, tarayıcı karelerinin geçen süreye bölünmesiyle ölçülür.

Three.js **0.180.0** ve OrbitControls yerel dosyalardan yüklenir. Kurulumdan sonra tarayıcı internet bağlantısına ihtiyaç duymaz. Grafana bağlantıları yerel 3301 portunu kullanır. [Three.js MIT lisansı](../viewer3d/web/vendor/LICENSE) ve [sürüm paketi](https://registry.npmjs.org/three/-/three-0.180.0.tgz).
