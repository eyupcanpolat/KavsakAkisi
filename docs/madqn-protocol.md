# MADQN 100 deney protokolü

Yeni doğrulamadan önce belirlenen seçim kuralı aşağıdadır. Eski doğrulama sonuçları daha önce görülmüştür. Bu bir model geliştirme çalışmasıdır.

1. 511 ve 512 tohumlarıyla S1, S2, S3 üzerinde çalıştırılan her adayın altı koşusunu kullan. Önce toplam teleportu, sonra toplam tamamlanmayan araç sayısını en aza indir. Aynı güvenilirlik düzeyinde koşu başına 0,60 × ortalama bekleme + 0,25 × yan rota ortalama bekleme + 0,15 × P95 bekleme değerinin altı koşu ortalamasını en aza indir. P95 en yakın üst sıra yöntemidir. Eşitlikte daha erken bölüm seçilir. Saniye cinsinden bu ölçüt genel beklemeye çoğunluk, daha az araç taşıyan yan yola dörtte bir ve uzun beklemelere ayrıca pay verir.
2. Adaylar 10, 20, …, 100. bölüm checkpoint'leridir. Son checkpoint ayrıca raporlanır. Ek profiller seçimde kullanılmaz. Aynı doğrulama verisiyle seçim ve raporlama iyimserlik yaratabilir. Sonuçlar nihai test değildir.
3. Kontrollü deneylerde 18 bölüm, aynı ağ başlangıcı 731, aynı keşif takvimi, aynı trafik tohum dizisi ve bölüm başına 12 karar kullan. Referans 90 saniye, çeşitli trafik, 50 bölümlük ödül, özgün normalizasyon ve yol gruplarıdır. Tek tek son 10 saniyelik gözlem, yalnız S1–S3, araç sayısı ağırlıklı gecikme, K3 ters girişinde doymayan dönüşüm ve çıkış kesimini ayırma etkilerini karşılaştır. Referans ve her varyantın son ağını değerlendir. Kısa tek başlangıçtan nedensel genelleme yapma.
4. Bekleme ve P95 tamamlanan yolculukları kapsar. Eksik koşularda ayrıca tüm girenlerin gözlenmiş beklemesini raporla. Bu alt sınır kalan yolculuğu içermez. Eksik koşuyu daha iyi bekleme gerekçesiyle başarılı ilan etme. Eski kayıtları aynı girdi, politika ve ölçüm tanımında kullan. Eksik dağılım ölçümlerini aynı yörünge için bir kez tamamla.

## Uygulama ve gerekçeler

Ana deneyler önceden belirlenen altı koldur. Eğitim başladıktan sonra 12 bölümlük eski ödülü doğrudan ayırmak için yedinci bir ek kontrol (original) çalıştırıldı. Bu ek kontrol 100 bölümlük yapılandırmayı veya checkpoint seçme kuralını değiştirmedi.

- reference, 50 bölüm sürümündeki gözlem ve ödülü 18 bölüme uyarlanmış ortak takvimle kullanır. Bütün kollar 16 örneklik minibatch, 4096 bellek, 0,85 indirim ve 32 güncellemede hedef kopyası kullanır. Ortak ağ tohumu 731, trafik tohumları 411 ve 412'dir.
- short, son 10 saniyeyi gözler. Giriş sayıları 90 saniye eşdeğerine çevrilir. Ödül ve karar süresi 90 saniyedir. Genel bekleme daha düşüktü ancak K1 ve K3'teki yan kuyruk her kararda sıfırlandı. 90 saniyelik pencerede sıfır oranı sırasıyla %32 ve %38 oldu. Ortak ortamda bilgi kapsamı için 90 saniye korundu.
- narrow, dokuz profil yerine S1–S3'ü aynı tohum sırasında tekrarlar. Tekrarlanan koşul sayısı da bu tanımın parçasıdır. Çeşitlilik genel beklemede belirgin avantaj getirmedi. Yan bekleme ve akış için çeşitli eğitim korundu.
- volume, iki yönün eşit gecikme ağırlığı yerine %75 oranında araç maruziyeti payını kullanır. Duruş teriminin dışında aynı formül korunur. Genel ve yan bekleme birlikte iyileşmedi. original ise 12 bölüm sürümünün tüm ödül formülünü, aynı çevrim gözlemiyle kullanır.
- scale, yalnız K3 ters girişini x/(20+x) ile ölçekler. Bu tek başına çift sayımı gidermez ve puanı kötüleştirdi. exit, giriş bölgesi dışında kalan kısa kesimi yerel gözlem ve yerel ödülden çıkarır. Tam ağın trafik raporu değişmez. Fiziksel ayrımın hem genel hem yan bekleme üzerindeki olumlu sonucu ve 10 saniyelik pencerenin yan kuyruk bilgisini kaybetmesi nedeniyle 100 bölümde exit tercih edildi. Eğitim takvimi 100 bölüme yayıldı. 1200 deneyim için minibatch 32 seçildi. Bu son iki değişikliğin etkisi ayrıca izole edilmedi.

## Fiziksel denetim

TraCI tarafından doğrulanan kontrollü bağlantılardaki otomobil hareketleri ve fazlar aşağıdadır. Dizinler sıfırdan başlar. Ana yeşil fazından sonraki devam fazı da korunur.

| Kavşak | İleri | Ters | Yan | Ayrı kesim |
|---|---|---|---|---|
| K1 | 143308542#8 · 0 | 670062907#6 · 0 | Newton ve Leibniz · 6 | — |
| K2 | 143308542#16 · 3 | 670062908#1 · 9 | Damm · 6 | — |
| K3 | 143308552#1 · 0 | 81639675#1 · 0 | Studio · 6 | 670062909#1 · 0, 3 ve 6 |

K3'ün 11. bağlantısı 81639675#1'den 670062909#1'e çıkar. İkinci kesimin 0 ve 1. bağlantıları tüm yeşil gruplarında hizmet alır. 511 tohumundaki arşivlenmiş S1–S3 şerit kayıtlarının her birinde ilk kesimdeki 70 araç kimliğinin tamamı ikinci kesimde de vardı. İkinci kesim ayrıca Studio'dan gelen araçları içerir. Eski ters talep sayacı iki kesimi aynı bölgeye birleştiriyor, aradaki iç şeritten sonra tekrar giriş sayabiliyordu. Mevcut üç senaryonun altı koşusunda referans kolundaki 72 ödül çevriminde ters giriş ortalaması 12,33, tepe 24, düzeltilmiş kolda ortalama 5,08, tepe 9 oldu. Politikalar da değiştiği için bu farkın tümü çift sayım olarak yorumlanamaz.

## K1 bulguları

50 bölümlük modelin mevcut senaryolardaki ilk altı K1 kararında ortalama Q değerleri dengeli, ana, yan sırasıyla −1,6735 / −1,6732 / −1,6090'dır. İlk seçimden sonra önceki planın yan olduğu 66 durumda ortalamalar −1,2397 / −1,0511 / −0,8930'dır. Aynı tercihin sürmesi gözlenir. Plan ve trafik birlikte değiştiği için yalnız önceki planın buna neden olduğu gösterilemez.

Uzun kuyruk cezası K1 için ortalama sıfırdı. Eşit yön ağırlığıyla hesaplanan yan gecikme katkısı −0,1454, ana gecikme −0,0765'ti. K1 yerel ödülü sürekli dengeli politikada −0,3329, ana politikada −0,3479, yan politikada −0,3604 oldu. Sabit referanslarda üç kavşağın planı birlikte değişir. Bu sıralama K1 için tek başına nedensel bir müdahale deneyi değildir. Sürekli yan seçimi için açık bir bonus, maske zorlaması veya yönlerin yer değiştirmesi bulunmadı.

## Ortam sözleşmesi ve tekrar üretim

`Corridor.agents` sırası K1, K2, K3. Her yerel vektör 15 boyutlu. Ortak durum aynı sırayla birleşen 45 sayıdır. Uygunluk maskeleri, ödüller ve gözlemler ajan anahtarlıdır. Takım ödülü yerel ödüllerin aritmetik ortalamasıdır. Süre sınırı son tam çevrimde truncation üretir. Erken doğal sonlanma yoktur. Son 30 saniye trafik raporunda kalır. Eski checkpoint'ler önceki kesim tanımını korur. Hızlı yolda aynı TraCI ve olay döngüsüyle eğitim için gereksiz CSV yazımı atlanır. Eğitim girdileri önceki örneklerle sınırlıdır. S1, S2 ve S3'ün gelecekte ayrışan profil kayıtlarında ilk 180 saniye aynı gözlem ve ödülü verdi.

Yeni bir çalışma alanında önceki iki model ve doğrulanmış çalışma arşivi gereklidir. Tamamlanmış eğitim klasörlerini koruyun. Hazır eğitim varsa ilgili eğitim adımlarını atlayın. Doğrulama aracı tamamlanan dosyaları yeniden kullanır.

```bash
source .venv/Scripts/activate
python -m rl.ablate
python -m rl.validation ablation
python -m rl.validation legacy --workers 2
python -m rl.train --config config/madqn100.json --episodes 100 --device cpu --output outputs/rl/pilot100
python -m rl.validation selection
python -m rl.validation extra
python -m rl.report100
python -m unittest discover -s tests -v
```

P95 için önceki arşivin altı benzersiz yolculuk dosyası kullanıldı. Diğer 18 benzersiz yörüngenin dağılımı yeniden çıkarıldı ve eski ölçüm değerleriyle çapraz doğrulandı. Aynı yörüngenin iki ayrı politika etiketi fazladan bağımsız gözlem sayılmaz.
