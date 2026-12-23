# Model seçimi

Toplam teleport, toplam tamamlanmayan ve ortalama P sırasıyla en aza indirilir. Eşit araç sayılarında ölçülebilen P tercih edilir. Tam eşitlikte eski aday, ardından küçük ağ tohumu ve erken bölüm tercih edilir.

0.60 × genel bekleme + 0.25 × yan yol bekleme + 0.15 × P95

Doğrulama S1–S3 ve 511, 512 trafik tohumlarını kapsar.
P, bekleme ölçümlerinin altı koşudaki eşit ağırlıklı ortalamasıdır.

## Sabitlenen modeller

| Yöntem | Eğitim bütçesi | Bölüm | Ağ tohumu | Teleport | Eksik | P | Ağırlık |
|---|---|---|---|---|---|---|---|
| MADQN | 100 | 10 | 731 | 0 | 0 | 56,358 | `models/madqn.pt` |
| QMIX | 100 | 10 | 731 | 0 | 0 | 56,482 | `models/qmix.pt` |
| MAPPO | 300 | 130 | 731 | 0 | 0 | 56,711 | `models/mappo.pt` |

## Aynı doğrulama koşularında bekleme

| Yöntem | Genel (sn) | Ana yol (sn) | Yan yol (sn) | P95 (sn) |
|---|---|---|---|---|
| Sürekli ana yol | 54,032 | 60,104 | 37,969 | 98,500 |
| MADQN | 54,281 | 61,565 | 34,956 | 100,333 |
| QMIX | 54,544 | 61,900 | 35,122 | 99,833 |
| MAPPO | 54,738 | 62,219 | 34,972 | 100,833 |

Sürekli ana yol doğrulama referansı 0 teleport, 0 tamamlanmayan araç, P 56,686.
Bu referans, genel bekleme ile yan yol beklemesi arasındaki ödünleşimi ve öğrenilmiş politikaların sürekli bir plan seçme eğilimini yorumlamak için tutulur.

Checkpoint yolları, SHA-256, eğitim ayarları ve adaylar [selection.json](selection.json) dosyasındadır.
