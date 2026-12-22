# MADQN davranış teşhisi

[İlk pilot](madqn.md) · [İki tohumla sonuç tabloları](madqn-results.md)

## Araştırma düzeni

Her politika için aynı ağ, aynı senaryo dosyası, aynı üretici, aynı tohum ve aynı başlangıç sinyalleri kullanılır. Ağ, üretilen rota ve config dosyalarının SHA-256 değerleri her eşleşmede denetlenir. S1, S2 ve S3 mevcut senaryolardır. Her birinde 511 ve 512 ile ayrı koşular vardır. Altı ek profil yalnız teşhis ve eğitim içindir. Nihai tohumlar 101, 202 ve 303 bu çalışmaya girmez.

| Profil | İleri ve ters yönün her biri (araç/sa) | Üç yan rotanın her biri (araç/sa) |
|---|---:|---:|
| main | 470 | 55 |
| side | 55 | 430 |
| balanced | 210 | 140 |
| switch | 0–450 sn 500, sonra 60 | 0–450 sn 60, sonra 450 |
| burst | 200 | 65, 270–630 sn 480 |
| low | 40 | 20 |

900 sn talep ve 300 sn boşalma korunur. Dengeli profil başlangıç rotası toplamlarını eşitler. Koridor boyunca bazı yan rotalar tekrar ana yola katıldığından kavşak yükleri eşit olmak zorunda değildir. S1 ve S3'te 140 ana, 60 yan araç planlanır. S2'de 196 ana, 60 yan araç vardır. Ana yol kökenlilerin oranı %70 ve %76,56'dır.

Fixed-Time orijinal pilot yolunu çalıştırır. Dengeli, ana ve yan yardımcı politikalar aynı `Corridor` ortamına girer ve yalnız doğrulama aracında bulunur. İlk 90 sn dengeli plan korunur. 90. saniyedeki karar 91. saniyede faz 0 doğrulanarak işlenir. Ödül, 91–180 örneklerinden hesaplanır. Değişim kararı öncesindeki ilk saniyenin araç hareketi önceki planla gerçekleşir, sınırdaki sinyal durumu iki planda da aynıdır. Son seçim 1080, son ödül 1170. Artan 30 sn genel ölçümlere dahildir. Son deneyimde gelecek değer sıfırlanır. Tam çevrimler arasında yeni karar alınmaz. Müdahale gecikmesi bir çevrime yaklaşabilir. Yön değiştirme deneyinde 450. saniye gözlemi eski talebe aittir.

## 12 bölümlük modelde teşhis

Bellekte ajan başına 144 geçiş, 12 süre sonu vardı. K1, K2, K3 sırasıyla 134, 117, 132 farklı gözlem içeriyordu. Son ağ bu örneklere tekrar uygulandığında dengeli / ana / yan sayıları 0/144/0, 17/127/0 ve 0/144/0 çıktı. Eski ağın eğitim dağılımında K2 için bazı farklı kararları vardı. Keşif açık seçim sayıları tek başına adaptasyon kanıtı değildir.

| Ajan | Q ortalaması D / A / Y | Karar anında sıfır yan kuyruk | Yan araç özelliğinin en büyüğü |
|---|---|---:|---:|
| K1 | −0,389 / −0,141 / −0,450 | %100 | 0,05 |
| K2 | −2,159 / −2,117 / −2,252 | %65,3 | 0,15 |
| K3 | −1,678 / −1,469 / −1,771 | %100 | 0,05 |

Faz indeksi ve geçen faz süresi ajan içinde sabitti. Anlık yan araç sayısının 20'ye bölünmesi küçük farkları dar bir aralığa sıkıştırıyordu. K1 ve K3 ana kuyruklarından bazıları 15 araçta kırpılıyordu. Aynı çevrim noktasında bakmak yan yoğunluğu gizleyebiliyor. Eski ödül açık bir plan bonusu içermez. Ancak toplam duruş ve toplam çıkış bileşenleri yoğun akışa daha fazla ağırlık verir. Kesintisiz 55 sn kuyruğun varlığına dayalı gösterge kuyruk büyüklüğünü ayırt etmez. Yardımcı politikaları aynı yörünge üzerinde iki formülle puanlayan tablo bu etkiyi trafik dağılımından bağımsız bir nedensellik iddiasına dönüştürmeden karşılaştırır.

## Yeni pilot

Eski checkpoint biçimi korunur. `reward.cycle` etkinse son tam çevrimden 15 sayı üretilir. İlk üç değer ileri, ters ve yan ortalama kuyruk / 10, sonraki üç aynı bölgelerde giriş / 20, sonraki üç tepe kuyruk / 20'dir. Ardından yan duruş / 90, üç aktif plan göstergesi, son değişim yaşı / 360 ve ana duruş / 90 gelir. Değerler 1'de kırpılır. Girişler her yönde araç kimlik kümelerinin ardışık saniyelerdeki farkıdır. Karar girdisinde gelecek talep, senaryo veya başka ajan bilgisi yoktur.

Bir yön grubunda D = toplam duran araç-saniye / max(1, çevrim başındaki araç sayısı + çevrimdeki girişler). Bu yerel duruş ölçüsü tamamlanmış yolculuk beklemesinden farklıdır. Q ortalama kuyruk, F yerel çıkış, C gerçek plan değişimi göstergesidir. T, kesintisiz yan kuyruk 55 saniyeyi aştığında biriken yan duran araç-saniye / 450 değeridir. Tek araç bekleme süresi olarak yorumlanamaz.

`r = −0,8 Q/10 − 0,8 (D_ana + D_yan)/60 − 0,25 T + 0,12 F/30 − 0,025 C`

Gecikme terimi iki yön grubuna aynı katsayıyı verir. Toplam kuyruk ve akış terimleri hacme duyarlı kalır. Ödül doğrudan aksiyon adına bağlı değildir. Plan değişimi maliyeti bütün yönlerde aynıdır. İndirim 0,85 ile uzun vadeli etkiler daha az ağırlık alır. Eski 0,99 çarpanı 144 adımda 0,2352 ve 299 adımda 0,05 tabanı veriyordu. Doğrusal keşif 600 kararda 1'den 0,05'e iner. 12. bölüm sonunda 0,772'dir. Bu seçim daha uzun keşif sağlar. En iyi program olduğu sınanmadı.

## Tekrar çalıştırma

```bash
source .venv/Scripts/activate
python -m unittest discover -s tests -v
python -m rl.train --config config/madqn50.json --episodes 50 --device cpu --output outputs/rl/pilot50
python -m rl.study --workers 3
python -m rl.analysis
```

Eğitim komutu yalnız yeni çıktı dizininde çalışır. Hazır pilotlar varsa bu adım atlanır. Çalışma aracı `outputs/rl/pilot12/last.pt` ve `outputs/rl/pilot50/last.pt` bekler. Yarım çalışmalarda mevcut JSON dosyalarını atlar. Yeni ölçüm için son iki komutta aynı yeni `--out` dizinini belirtin. Deney sırasında her görev ayrı SUMO süreci kullanır. Sonuçlar `outputs/rl/study` altında saklanır. `results.csv` her koşuyu, `decisions.csv` seçim ve uygulamayla birlikte gözlemleri, maskeleri ve Q değerlerini, `replay.json` özellik dağılımlarını ve yeniden hesaplanan Q istatistiklerini içerir. Eğitimdeki Q sütunları ise o sıradaki çevrimiçi ağın güncelleme öncesi bölüm ortalamalarıdır.

## Ölçülen eğitim ve sonuçlar

Bağımsız CPU eğitimi 285,83 sn, bölüm ortalaması 5,72 sn sürdü. Bu duvar süresi eğitim döngüsünü ve dosya yazımını içerir. Bazı doğrulama ve test süreçleri eşzamanlı çalıştı. İlk 50 bölümde 411–416 kullanıldı. Kayıtlar `outputs/rl/pilot50/episode_{10,20,30,40,50}.pt` ve `last.pt` altında. Son iki dosya aynı içeriğe sahip. Her ajanda 600 deneyim, 585 güncelleme ve 18 hedef ağ eşitlemesi var.

| Ajan | Eğitim D/A/Y | Ortalama ödül | Güncelleme başına Huber | İlk ağırlıklardan L2 uzaklığı | Farklı gözlem |
|---|---|---:|---:|---:|---:|
| K1 | 143/216/241 | −0,3227 | 0,08639 | 5,119 | 558 |
| K2 | 180/191/229 | −0,8836 | 0,42855 | 6,166 | 560 |
| K3 | 134/176/290 | −0,6424 | 0,23851 | 5,623 | 579 |

Ortalama takım ödülü −0,6162. Eski ve yeni eğitimde hem formül hem trafik karışımı değiştiğinden ham ödül farkı performans ölçütü değildir. Belleklerde terminal geçişlerde 3 kapalı, diğerlerinde 3 açık maskeden sapma yoktu. Yan kuyruk özelliğinin sıfır olduğu gözlem oranları K1, K2, K3 için sırasıyla %37,7, %24,2, %33,8 oldu. K3 ters giriş sayısı gözlemlerin yaklaşık %20'sinde normalizasyon tavanına ulaştı.

### Keşifsiz davranış

Her hücrede dengeli / ana / yan seçim adetleri vardır. 90 saniyede bir geri okunan plan her seçimle eşleşti. Aynı planın yeniden seçilmesi değişim sayılmaz. Mevcut senaryolarda eski model 216 seçimde 18 gerçek değişim, yeni model 45 gerçek değişim yaptı. Yardımcı profillerde sırasıyla 36 ve 110 değişim yapıldı.

| Ajan | İlk model S1–S3 | Yeni model S1–S3 | İlk model ek profiller | Yeni model ek profiller |
|---|---|---|---|---|
| K1 | 0/72/0 | 0/0/72 | 4/140/0 | 21/12/111 |
| K2 | 0/72/0 | 6/60/6 | 0/144/0 | 38/91/15 |
| K3 | 0/72/0 | 53/5/14 | 0/144/0 | 71/12/61 |

K1 ilk karar anında 511 tohumuyla ana yoğunlukta ana, yan yoğunlukta yan, düşük trafikte dengeli seçti. S1–S3'te ise sürekli yan seçti. K2 bu üç senaryoda hep aynı 12 adımlık diziyi izledi. İlk karar dengeli, sonraki on karar ana, son karar yan oldu. Bu diziden trafik duyarlılığı çıkarılamaz.

Yön değişiminde K3'ün aktif planı ve normalize plan yaşı 450 ve 540. saniyelerde aynıydı. 511 tohumunda son çevrimdeki yan giriş 2'den 11'e, 512'de 1'den 11'e çıktı. İki tohumda da en yüksek Q dengeliden yana geçti ve 541. saniyede yan plan doğrulandı. 511'de D/A/Y değerleri (−3,676 / −3,956 / −3,800) iken (−2,548 / −2,705 / −2,415) oldu. Diğer trafik girdileri de değiştiği için bu sonuç tek bir özelliğe atfedilemez.

### Yorum ve sonraki deney

Eski ödül S1–S3'ün her birinde sabit ana planı en yüksek puanladı. Yan yoğunlukta ve geçici yan artışta sabit yan plan öne geçti. Her durumda ana planı ödüllendiren bir kural bulgusu yok. Yeni ödülde de üç mevcut senaryoda ana plan öndeydi. Yeni model bu avantajı yakalayamadı. Eski modelin altı mevcut koşusunun tamamı sabit ana politikasıyla birebir aynıydı. Bu referansa karşı ek kazanımı sıfırdır. Ancak ek profillerde eski modelin dört koşusu sabit ana ile farklıydı.

S1–S3'te yeni modelin genel beklemesi ana plana göre sırasıyla yaklaşık 10,00, 9,55 ve 10,18 sn daha yüksek. Yan kökenli araçların beklemesi sırasıyla 3,51, 4,10 ve 1,28 sn azaldı. Tamamlanmayan araçlar özellikle yan yoğunlukta ve yön değişiminde sonuçları etkiler. Yeni modelde bu iki profilin ortalama eksik sayıları 9 ve 4, sabit yanda her ikisi sıfır. Yalnız tamamlanan yolculuklara bakan bekleme bu nedenle yanıltıcı olabilir. Tüm 108 koşuda teleport sıfırdı.

300 bölüme geçmeden önce aynı eğitim bütçesinde tek değişkenli deneyler yapılmalı. Önce çevrim gözlemi, sonra trafik karışımı, ödül ve keşif programının etkilerini ayrı ölçün. K3 ters giriş ölçeğini yalnız eğitim örnekleriyle kalibre edin. Birden fazla bağımsız ağ başlangıcı, yan bekleme ve tamamlanma kısıtlarıyla birlikte sabit ana referansını kullanın. 300 bölümde keşif ufkunu ayrıca seçin. Mevcut 50 bölüm ayarı değiştirilmezse sonraki 250 bölümde epsilon 0,05 kalır. 511/512 davranış teşhisinde görüldüğü için nihai performans iddiasında kullanılamaz. Nihai tohumları politika ve seçim ölçütleri dondurulana kadar kapalı tutun.
