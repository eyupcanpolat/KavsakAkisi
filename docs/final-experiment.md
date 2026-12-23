# Nihai deney

Git Bash'te proje kökünden çalıştırın. Linux konteynerleri için Docker Desktop'ın çalışır durumda olması gerekir.

```bash
source .venv/Scripts/activate
docker compose up -d --build --wait --wait-timeout 180 kafka spark decision clickhouse collector history grafana
python -m rl.final_experiment all --id final-v1
python -m unittest discover -s tests
```

Temiz kurulumda Python 3.11 ile `py -3.11 -m venv .venv` çalıştırın. Ortamı etkinleştirdikten sonra `python -m pip install -r requirements.txt -r requirements-streaming.txt -r requirements-rl.txt` ile bağımlılıkları kurun.

## Önceki adayları hazırlama

100 bölümlük çıktılar yerelde varsa protokol `outputs/rl/pilot100/episode_10.pt`, `outputs/rl/qmix100/episode_10.pt` ve `outputs/rl/mappo100/episode_30.pt` dosyalarını kullanır. Arşiv başka yerdeyse, aynı alt dizin yapısıyla `--prior DIZIN` verin.

Temiz kurulumda eski checkpoint'ler elinizde bulunmuyorsa, aşağıdaki komutlar mevcut 100 bölümlük yapılandırmalarla gerekli adayları ayrı bir dizinde üretir. Ardından nihai komuta `--prior outputs/recreated-prior` ekleyin. Bu komutları her algoritma için boş bir hedef dizinde başlatın.

```bash
python -m rl.train --episodes 100 --device cpu --config config/madqn100.json --output outputs/recreated-prior/pilot100
python -m rl.team qmix --episodes 100 --device cpu --output outputs/recreated-prior/qmix100
python -m rl.team mappo --episodes 100 --device cpu --output outputs/recreated-prior/mappo100
python -m rl.final_experiment all --id final-v1 --prior outputs/recreated-prior
```

## Protokol ve kesintiden devam

- `all` sırasıyla `train`, `select` ve `evaluate` aşamalarını yürütür. Aynı deney kimliği ve aynı seçeneklerle komutu yeniden çalıştırın. Her aşama ayrı da başlatılabilir. Yeni protokol veya yeni ağ başlangıçları için yeni kimlik kullanın.
- Ağırlıklar sabitlendikten sonra yalnızca nihai koşuları sürdürmek için `python -u -m rl.final_experiment evaluate --id final-v1` çalıştırın. Karar zaman aşımıyla kesilen Threshold koşusu aynı girdiler ve yeni Kafka koşu kimliğiyle tekrar başlar. Önceki denemenin günlükleri ve doğrulanmış koşular korunur.
- Varsayılan ağ tohumu 731'dir. Örneğin `--init-seeds 731 811 911` her algoritma için üç bağımsız ağ başlangıcı üretir. Trafik tohumları, profil sırası ve simülasyon bütçesi tüm eğitimlerde ortaktır. CPU eğitimleri sıralıdır. Her 300 bölümlük eğitim 3600 koridor kararı üretir. MADQN ve QMIX keşif olasılığını bu bütçe boyunca düşürür. MAPPO kategorik örneklemeyi korur ve entropi katsayısını son rollout güncellemesine kadar sıfıra yaklaştırır.
- `training/` altında her bölümde güncellenen devam kaydı ve her 10 bölümde bir aday checkpoint vardır. Doğrulama sonuçları `validation/` altında koşu bazında saklanır. 511 ve 512 ile sıra toplam teleport, toplam tamamlanmayan araç ve P üzerinden belirlenir. Önceki seçilmiş adaylar aynı koşullarda tekrar ölçülür.
- `selection.json` nihai değerlendirmeden önce sabitlenir. `state/` altında tamamlanmış koşuların kimliği ile girdileri ve kritik çıktıların SHA-256 değerleri kayıtlıdır. Spark ölçümünün alınması kesilirse simülasyonu tamamlanmış koşu için doğrulama Kafka üzerinden yeniden denenir. Kafka saklama süresi aşılırsa, yalnızca ilgili `.simulated` işaretini arşivleyip çalışmayı tekrarlayın.
- `reproducibility.json` yapılandırmaları, tohumları, girdi ve kaynak özetlerini, SUMO, Python ve PyTorch sürümlerini kaydeder. `report.md` temel karşılaştırma, RL eki ve akış raporuna bağlantı verir. `runs.csv` 45 koşunun, `summary.csv` senaryo ve yöntem istatistiklerinin, `paired_runs.csv` her eşleşmenin kaydıdır. Grafikte hata çubukları örnek standart sapmasıdır ve trafik ölçümlerinde alt uç sıfırda kesilir.

## Grafana ve teslim

45 koşu ve arşiv doğrulamaları tamamlanınca history servisi `manifest.json` ve `runs.csv` dosyalarını alır. Grafana'da **Deney karşılaştırması → Aşama → Nihai** altında deney kimliğini seçin. Aşağıdaki sorgu her yöntem için dokuz kayıt göstermelidir. Arşivdeki önceki deneyler **Arşiv** filtresinden görülebilir.

```bash
docker compose exec -T clickhouse clickhouse-client --user observer --query "SELECT controller, count() AS kosu FROM traffic.results WHERE experiment='final-v1' GROUP BY controller ORDER BY controller"
```

`outputs/experiments/final-v1/selected-models.zip` içinde yalnızca üç yerel karar ağırlığı ve seçim üstverisi vardır. Replay buffer, hedef ağlar, merkezi eğitim ağları ve optimizer kayıtları eğitim dizininde kalır. Paketi yeniden oluşturmak için `python -m rl.final_experiment package --id final-v1` çalıştırın. Temiz kurulumda yalnızca politika çalıştırmak için ZIP'i açın ve örneğin `python pilot.py --scenario S1 --seed 511 --control qmix --model models/qmix.pt` komutunu kullanın. `--model` yolunu ZIP'i açtığınız konuma göre verin.
