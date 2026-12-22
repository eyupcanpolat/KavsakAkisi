# QMIX ve MAPPO ile koridor kontrolü

## Bilgi sınırları ve ödül

Ortam `rl/env.py` içindeki Corridor sınıfıdır. K1, K2, K3 sırasıyla her ajan geçmiş 90 saniyeden ileri, ters ve yan yol için ortalama kuyruk, giriş ve tepe kuyruk, yan gecikme, üç plan biti, plan yaşı ve ana gecikme gözler. K3'te 670062909#1 çıkışı giriş sayımına katılmaz. MADQN 100 ile aynı ölçek korunur. Yerel vektör 15, sıralı birleşim 45 boyutludur. Gelecek talep, olay takvimi, senaryo kimliği ve sonuçlar ağ girdilerine dahil edilmez. Ajanlar fiziksel olarak farklı kavşakları yönettiğinden ayrı ağlar kullanır. Kimlik, ağın sıra numarasıyla belirlenir.

İlk 90 saniye ölçümden sonra 90–1080 saniyelerinde 12 ortak karar alınır. Dengeli, ana, yan planları sırasıyla 0, 1, 2'dir. Faz başlangıcı ve asgari süre kontrol edilir. Uygulanan plan bir saniye sonra okunur. 1170'te yeni tam çevrim kalmaz. Kalan 30 saniyede son plan sürer, ölçüm 1200'e kadar devam eder. Sonraki maske boş olduğunda devam değeri sıfırdır. Erken doğal bitiş terminal, zaman sınırı truncation olarak işlenir.

Yerel ödül yaklaşık kuyruk ve duruş maliyetini akışla dengeler. Formül
`−0.8 kuyruk/10 − 0.4 (ana_gecikme + yan_gecikme)/30 − 0.25 side_tail + 0.12 çıkış/30 − 0.025 değişim`.
Burada son yan yol cezası, 55 saniye eşiği için ortamın hesapladığı side_tail değeridir. QMIX ve MAPPO üç yerel ödülün ortalamasını kullanır. MADQN her ajanı ayrı ödülle eğitir. Bu yüzden yöntemler arası farkın tamamı ağ mimarisine atfedilemez. Plan tercihi için doğrudan bonus yoktur.

## QMIX

Amaç, kavşakların bağımsız seçebileceği eylemlerle takımın indirimli değerini artırmaktır. Her ajan 15 → 64 → 64 → 3 ReLU ağıyla fayda üretir. Durumdan iki hiper ağ ile elde edilen ağırlıklara softplus ve pozitif ölçek uygulanır. Karıştırıcı

`Qtot = ELU(u W1(s) + b(s)) W2(s) + V(s)`

biçimindedir. u üç seçilmiş faydayı içerir. İlk ara katman 16 boyutludur. ELU artan, iki ağırlık matrisi negatif olmayan değerler içerdiğinden her yerel faydaya göre kısmi türev sıfır veya pozitiftir. Bu yapı bazı ortak eylem etkileşimlerini temsil edemez. Yürütmede maskeli yerel argmax yeterlidir.

Bir kayıt aynı çevrimin üç gözlem, maske ve eylemini birlikte taşır. Çevrimiçi ağ sonraki geçerli eylemleri seçer, hedef ağlar değeri hesaplar. Hedef takım ödülü artı 0.85 × sonraki Qtot'tur. Son çevrimde yalnız ödül kalır. Huber kaybı, Adam 0.0005, 4096 kayıt, 32 örnek, her 32 güncellemede hedef kopyası kullanılır. Keşif 1200 adımda 1'den 0.05'e iner. Kapasite pilotun tamamını kapsar. MADQN ile aynı örneklem boyutu ve hedef aralığı korunur. İki ağ katmanının birlikte değişmesi nedeniyle başlangıç öğrenme hızı MADQN'den düşüktür.

## MAPPO

Üç ayrı 15 → 64 → 64 → 3 tanh aktör geçersiz logitleri eksi sonsuza maskeler. Eğitimde kategorik dağılımdan örnek çekilir ve eski log olasılık saklanır. Merkezi 45 → 64 → 64 → 1 tanh değer ağı yalnız eğitimde kullanılır. Değerlendirmede en yüksek geçerli olasılık seçilir.

`δ = r + γ V(s') − V(s)`, `A = δ + γ λ A_sonraki`, `R = A + V(s)`. Terminalde sonraki değer sıfırdır. Kesintide geçerli devam varsa sonraki değer kullanılır. İki durumda da avantaj zinciri kesilir. λ = 0.95 kısa dizide çok adımlı bilgi taşır. Beş bölümdeki 60 ortak adım, 20'lik üç mini grup ve dört karıştırılmış geçiş için yeterlidir. Güncelleme sonrası veri silinir.

Ajan başına `ρ = exp(log π − log π_eski)`. Amaç normalize avantajla `min(ρ A, clip(ρ, 0.8, 1.2) A)` ortalamasını büyütür. Toplam kayıp negatif amaç, 0.5 × değer karesel hatası ve −0.01 × entropi toplamıdır. Adam 0.0003 ve kırpma, aynı örnekler tekrar kullanılırken büyük değişimleri sınırlar. Entropi katsayısı keşfi destekler. İki yöntemde de yerel ve merkezi gradyan normları ayrı ayrı 5 ile sınırlanır. Bu değerler pilot başlangıçlarıdır, optimum oldukları gösterilmemiştir.

## Git Bash ile çalıştırma

Proje kökünde mevcut sanal ortam ve isteğe bağlı PyTorch kullanılır. Toplu komut önce her iki beş bölümlük kontrolü ve ağırlık değişimini denetler. Ardından bağımsız CPU eğitimlerini, seçim koşularını ve raporu çalıştırır. Mevcut MADQN arşivleri doğrulama için gereklidir. Eksik veya uyumsuz koşu klasörüne yazılmaz.

```bash
source .venv/Scripts/activate
python -m unittest discover -s tests -v
python -m rl.qmix_check
python -u -m rl.team_pilot
```

İkinci Python komutu eski MADQN 100 eğitiminin ilk 10 bölümünden çevrimdışı gradyan denetimidir. Model kaydetmez. Tekil işlemler için aşağıdaki örneklerde eğitim çıktısını boş klasöre yönlendirin. Toplu çalıştırmanın ürettiği klasörler doluysa eğitimleri tekrarlamayın.

```bash
python -m rl.team qmix --config config/qmix.json --device cpu --episodes 100 --output outputs/rl/qmix100
python -m rl.team mappo --config config/mappo.json --device cpu --episodes 100 --output outputs/rl/mappo100
python -m rl.team qmix --resume outputs/rl/qmix100/episode_50.pt --episodes 100
python -m rl.team_study qmix
python -m rl.team_study mappo
python -m rl.team_report
python pilot.py --scenario S2 --seed 511 --control mappo --model outputs/rl/mappo100/last.pt --gui
python experiments.py --control fixed-qmix --seeds 511 512 --model outputs/rl/qmix100/last.pt
python experiments.py --control fixed-mappo --seeds 511 512 --model outputs/rl/mappo100/last.pt
```

`--device cuda` isteğe bağlıdır. Devam komutunda bölüm sayısı mutlak hedeftir. Yeni dizin otomatik oluşturulur. Kayıtlar yerel ve merkezi ağları, optimizer, rastgelelik durumlarını, geçmişi, QMIX hedeflerini ve belleğini veya MAPPO geçişlerini içerir. Aynı cihazda sürdürme tercih edilir. Her 10 bölümde episode_N.pt, sonda last.pt oluşur. learning.csv içinde her bölüm için üç ajan satırı bulunur. Güncellemesiz bölümün kaybı boştur. curve.svg gerçek ölçüm noktalarını gösterir. runtime.json devam durumunda yalnız son oturumu ölçer. Eğitim çıktıları outputs/ altında tutulur.

## Seçim ve manuel kontroller

[Önceden belirlenen MADQN protokolü](madqn-protocol.md) geçerlidir. Başlangıç 731, trafik 411–422, doğrulama 511 ve 512. S1, side, main, balanced, switch, S2, burst, low, S3 sırayla tekrarlanır. 101, 202, 303 ayrılmıştır. S1–S3 ağ, rota ve ayar özetleri eski arşivle aynı olmalıdır. Önce toplam teleport, sonra tamamlanmayan araçlar, ardından altı koşunun ortalama P değeri ve eşitlikte erken bölüm seçilir. P = 0.60 genel + 0.25 yan + 0.15 P95 bekleme. Bekleme tamamlanan araçlar içindir. Girenlerin gözlenen beklemesi alt sınırdır. switch ve burst seçimden sonra ayrı ölçülür. İki tohum ve tek eğitim başlangıcı genelleme için sınırlıdır.

`outputs/rl/team-study/report.md` içindeki seçilen ve son satırları, puan CSV'lerini ve gerçek plan değişimlerini karşılaştırın. GUI'de seçilen bölüm için last.pt yerine ilgili episode_N.pt yolunu kullanın. Deney klasöründe policy.json model özetini, ajan CSV'sinde verified değerlerini ve summary.json içinde eksik araçları kontrol edin. Öğrenilmiş politikalar doğrudan TraCI kullanır. ClickHouse ve Grafana karşılaştırma ekranına deney arşivinden aktarılır. Canlı Kafka yayınını açmazlar.
