# Teslim ve temiz kurulum

Python 3.11 (Windows x64) ve Linux konteynerleriyle Docker Desktop kullanın. İlk bağımlılık kurulumu ve Docker imajlarının ilk derlenmesi internet gerektirir. Proje kökünde PowerShell ile:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe pilot.py --scenario S1 --control fixed --seed 101
.\.venv\Scripts\python.exe -m viewer3d --scenario S1 --control fixed
```

3B izleyici için http://127.0.0.1:8765/ adresini açın. Terminalde Ctrl+C ile sonlandırın. Three.js dosyaları ve lisansı yerel olarak teslim edilir. SUMO ağı sabitlenmiş Python paketinin içindedir; ayrıca bilgisayara özgü bir ağ yolu ayarlamak gerekmez.

## Zorunlu akış ve kontrol

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-streaming.txt
docker compose config -q
docker compose up -d --build --wait --wait-timeout 180
.\.venv\Scripts\python.exe pilot.py --scenario S2 --control threshold --seed 101
.\.venv\Scripts\python.exe pilot.py --scenario S3 --control threshold --seed 101
```

Grafana: http://127.0.0.1:3301/ (canlı trafik, deney ve sistem panoları). Fixed-Time ve Threshold PyTorch gerektirmez. Deney arşivi varsa history servisi `outputs/experiments/final-v1/manifest.json` ve `runs.csv` dosyalarını otomatik okur.

## Ek öğrenilmiş politikalar

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-rl.txt
.\.venv\Scripts\python.exe -m viewer3d --scenario S3 --control qmix
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

MADQN ve MAPPO için `--control madqn` veya `--control mappo` kullanın. Arşiv teslim paketinde sabit ağırlıklar `outputs/experiments/final-v1/models/` ve seçim kaydı birlikte bulunur. Sadece kaynak kod alınmışsa `docs/final-results/selected-models.zip` dosyasını ayrı bir dizine açıp `--model` ile ağırlığı belirtin. ZIP içindeki `models.json` üstveridir. `selection.json` içindeki mutlak checkpoint yolları tarihsel eğitim kaydıdır; çıkarım için göreli `weights` kullanılır.

## Teslim içeriği

- Kök Python modülleri, `config/`, `control/`, `streaming/`, `spark/`, `monitoring/`, `docker/`, `examples/`, `rl/`, `viewer3d/`, `tests/` ve Compose/bağımlılık dosyaları.
- `docs/` içindeki akademik DOCX/PDF, deney belgeleri, 45 koşuluk CSV tabloları, model paketi, lisans ve grafikler.
- `outputs/experiments/final-v1/` altındaki `inputs/`, `state/`, `models/`, `baseline/`, kök raporlar, CSV/JSON ve model ZIP; doğrulanabilir deney arşivi.
- Dışarıda bırakılacaklar: `.venv`, tüm `__pycache__`, `.git`, kişisel IDE/ajan ayarları, diğer `outputs` alt dizinleri, `training/`, `validation/` ham eğitim/doğrulama klasörleri, SQLite geçici çalışma dosyaları ve checkpoint'ler. Doğrulama skorları CSV olarak korunur.

Nihai deneyleri veya 900 bölümlük eğitimi tekrar başlatmak teslimi incelemek için gerekli değildir. Kaynak ve arşiv ayrı olarak değerlendirilebilir. Deney girdileri ve hash kayıtları arşivde yer alır.
