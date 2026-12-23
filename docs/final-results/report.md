# Kavşak Akışı nihai deney raporu

Deney **final-v1** · 45 doğrulanmış koşu · S1, S2, S3 · 101, 202, 303.
Her senaryo ve tohumda yöntemler aynı ağ, rota, talep, başlangıç girdileri ve 1 sn simülasyon adımını kullandı.
Öğrenilmiş modeller doğrulama sonrası sabitlendi. Nihai kararlar deterministik ve ağırlıklar sabittir.

## Temel karşılaştırma · Fixed-Time ve Threshold

[Bağımsız temel deney raporu](baseline/report.md) · [Kapalı çevrim ölçümleri](control_report.md)

## Ek karşılaştırma · MADQN, QMIX ve MAPPO

[Model seçimi ve sürekli ana yol doğrulama referansı](model_selection.md) · [Karşılaştırma grafikleri](comparisons.svg)
Sürekli ana yol referansı, kazancın uyarlamadan mı yoksa ana yol ağırlıklı sabit bir plandan mı kaynaklanabileceğini değerlendirmeye yardımcı olur. Referans doğrulama tohumlarında ölçüldü.

## Trafik ölçümleri

| Senaryo | Yöntem | Ölçüm | n | Ortalama | Örnek SS |
|---|---|---|---|---|---|
| S1 | Fixed-Time | Bekleme (sn/araç) | 3 | 61,860 | 1,362 |
| S1 | Fixed-Time | P95 bekleme (sn) | 3 | 109,333 | 1,528 |
| S1 | Fixed-Time | Ana bekleme (sn) | 3 | 72,912 | 1,025 |
| S1 | Fixed-Time | Yan bekleme (sn) | 3 | 36,072 | 2,918 |
| S1 | Fixed-Time | Duran (araç) | 3 | 4,281 | 0,119 |
| S1 | Fixed-Time | Tepe (araç) | 3 | 18,667 | 0,577 |
| S1 | Fixed-Time | Seyahat (sn/araç) | 3 | 120,735 | 1,533 |
| S1 | Fixed-Time | Hız (m/s) | 3 | 2,287 | 0,056 |
| S1 | Fixed-Time | Aktif araç/sa | 3 | 674,667 | 10,066 |
| S1 | Fixed-Time | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S1 | Fixed-Time | Zaman kaybı (sn/araç) | 3 | 77,332 | 1,163 |
| S1 | Fixed-Time | Doluluk (%) | 3 | 9,568 | 0,230 |
| S1 | Fixed-Time | Duruş | 3 | 307,000 | 1,000 |
| S1 | Fixed-Time | CO₂ (kg) | 3 | 48,763 | 0,216 |
| S1 | Fixed-Time | Varan araç | 3 | 200,000 | 0,000 |
| S1 | Fixed-Time | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S1 | Fixed-Time | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S1 | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S1 | Fixed-Time | Teleport | 3 | 0,000 | 0,000 |
| S1 | Fixed-Time | Gerçekleşen plan değişikliği | 3 | 0,000 | 0,000 |
| S1 | Threshold | Bekleme (sn/araç) | 3 | 52,643 | 0,678 |
| S1 | Threshold | P95 bekleme (sn) | 3 | 99,333 | 3,512 |
| S1 | Threshold | Ana bekleme (sn) | 3 | 59,357 | 2,359 |
| S1 | Threshold | Yan bekleme (sn) | 3 | 36,978 | 3,451 |
| S1 | Threshold | Duran (araç) | 3 | 3,674 | 0,139 |
| S1 | Threshold | Tepe (araç) | 3 | 16,667 | 2,082 |
| S1 | Threshold | Seyahat (sn/araç) | 3 | 110,122 | 0,577 |
| S1 | Threshold | Hız (m/s) | 3 | 2,576 | 0,071 |
| S1 | Threshold | Aktif araç/sa | 3 | 688,000 | 6,928 |
| S1 | Threshold | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S1 | Threshold | Zaman kaybı (sn/araç) | 3 | 66,739 | 0,893 |
| S1 | Threshold | Doluluk (%) | 3 | 8,361 | 0,243 |
| S1 | Threshold | Duruş | 3 | 276,667 | 2,517 |
| S1 | Threshold | CO₂ (kg) | 3 | 44,885 | 0,574 |
| S1 | Threshold | Varan araç | 3 | 200,000 | 0,000 |
| S1 | Threshold | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S1 | Threshold | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S1 | Threshold | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S1 | Threshold | Teleport | 3 | 0,000 | 0,000 |
| S1 | Threshold | Gerçekleşen plan değişikliği | 3 | 6,667 | 5,033 |
| S1 | MADQN | Bekleme (sn/araç) | 3 | 51,092 | 2,439 |
| S1 | MADQN | P95 bekleme (sn) | 3 | 96,000 | 3,464 |
| S1 | MADQN | Ana bekleme (sn) | 3 | 57,576 | 2,908 |
| S1 | MADQN | Yan bekleme (sn) | 3 | 35,961 | 3,221 |
| S1 | MADQN | Duran (araç) | 3 | 3,557 | 0,245 |
| S1 | MADQN | Tepe (araç) | 3 | 15,667 | 1,155 |
| S1 | MADQN | Seyahat (sn/araç) | 3 | 108,977 | 2,886 |
| S1 | MADQN | Hız (m/s) | 3 | 2,641 | 0,134 |
| S1 | MADQN | Aktif araç/sa | 3 | 690,667 | 8,327 |
| S1 | MADQN | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S1 | MADQN | Zaman kaybı (sn/araç) | 3 | 65,599 | 2,769 |
| S1 | MADQN | Doluluk (%) | 3 | 8,032 | 0,468 |
| S1 | MADQN | Duruş | 3 | 282,667 | 1,528 |
| S1 | MADQN | CO₂ (kg) | 3 | 44,631 | 0,882 |
| S1 | MADQN | Varan araç | 3 | 200,000 | 0,000 |
| S1 | MADQN | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S1 | MADQN | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S1 | MADQN | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S1 | MADQN | Teleport | 3 | 0,000 | 0,000 |
| S1 | MADQN | Gerçekleşen plan değişikliği | 3 | 7,333 | 2,309 |
| S1 | QMIX | Bekleme (sn/araç) | 3 | 52,005 | 2,500 |
| S1 | QMIX | P95 bekleme (sn) | 3 | 98,000 | 2,646 |
| S1 | QMIX | Ana bekleme (sn) | 3 | 58,564 | 3,701 |
| S1 | QMIX | Yan bekleme (sn) | 3 | 36,700 | 3,662 |
| S1 | QMIX | Duran (araç) | 3 | 3,613 | 0,241 |
| S1 | QMIX | Tepe (araç) | 3 | 15,333 | 0,577 |
| S1 | QMIX | Seyahat (sn/araç) | 3 | 109,462 | 2,788 |
| S1 | QMIX | Hız (m/s) | 3 | 2,624 | 0,122 |
| S1 | QMIX | Aktif araç/sa | 3 | 686,667 | 4,619 |
| S1 | QMIX | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S1 | QMIX | Zaman kaybı (sn/araç) | 3 | 66,080 | 2,756 |
| S1 | QMIX | Doluluk (%) | 3 | 8,170 | 0,445 |
| S1 | QMIX | Duruş | 3 | 275,333 | 2,309 |
| S1 | QMIX | CO₂ (kg) | 3 | 44,673 | 1,042 |
| S1 | QMIX | Varan araç | 3 | 200,000 | 0,000 |
| S1 | QMIX | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S1 | QMIX | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S1 | QMIX | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S1 | QMIX | Teleport | 3 | 0,000 | 0,000 |
| S1 | QMIX | Gerçekleşen plan değişikliği | 3 | 17,333 | 1,155 |
| S1 | MAPPO | Bekleme (sn/araç) | 3 | 51,627 | 2,177 |
| S1 | MAPPO | P95 bekleme (sn) | 3 | 98,000 | 2,646 |
| S1 | MAPPO | Ana bekleme (sn) | 3 | 58,540 | 3,505 |
| S1 | MAPPO | Yan bekleme (sn) | 3 | 35,494 | 2,975 |
| S1 | MAPPO | Duran (araç) | 3 | 3,600 | 0,226 |
| S1 | MAPPO | Tepe (araç) | 3 | 15,333 | 0,577 |
| S1 | MAPPO | Seyahat (sn/araç) | 3 | 108,760 | 2,257 |
| S1 | MAPPO | Hız (m/s) | 3 | 2,633 | 0,119 |
| S1 | MAPPO | Aktif araç/sa | 3 | 689,333 | 6,110 |
| S1 | MAPPO | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S1 | MAPPO | Zaman kaybı (sn/araç) | 3 | 65,368 | 2,241 |
| S1 | MAPPO | Doluluk (%) | 3 | 8,079 | 0,409 |
| S1 | MAPPO | Duruş | 3 | 270,000 | 4,583 |
| S1 | MAPPO | CO₂ (kg) | 3 | 44,325 | 0,738 |
| S1 | MAPPO | Varan araç | 3 | 200,000 | 0,000 |
| S1 | MAPPO | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S1 | MAPPO | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S1 | MAPPO | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S1 | MAPPO | Teleport | 3 | 0,000 | 0,000 |
| S1 | MAPPO | Gerçekleşen plan değişikliği | 3 | 4,333 | 2,082 |
| S2 | Fixed-Time | Bekleme (sn/araç) | 3 | 72,027 | 1,947 |
| S2 | Fixed-Time | P95 bekleme (sn) | 3 | 124,000 | 6,245 |
| S2 | Fixed-Time | Ana bekleme (sn) | 3 | 79,558 | 4,018 |
| S2 | Fixed-Time | Yan bekleme (sn) | 3 | 47,428 | 7,328 |
| S2 | Fixed-Time | Duran (araç) | 3 | 6,492 | 0,210 |
| S2 | Fixed-Time | Tepe (araç) | 3 | 28,000 | 0,000 |
| S2 | Fixed-Time | Seyahat (sn/araç) | 3 | 136,874 | 3,014 |
| S2 | Fixed-Time | Hız (m/s) | 3 | 2,073 | 0,054 |
| S2 | Fixed-Time | Aktif araç/sa | 3 | 900,000 | 12,000 |
| S2 | Fixed-Time | Tümü araç/sa | 3 | 768,000 | 0,000 |
| S2 | Fixed-Time | Zaman kaybı (sn/araç) | 3 | 90,899 | 3,153 |
| S2 | Fixed-Time | Doluluk (%) | 3 | 14,021 | 0,511 |
| S2 | Fixed-Time | Duruş | 3 | 461,000 | 30,116 |
| S2 | Fixed-Time | CO₂ (kg) | 3 | 69,829 | 1,650 |
| S2 | Fixed-Time | Varan araç | 3 | 256,000 | 0,000 |
| S2 | Fixed-Time | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S2 | Fixed-Time | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S2 | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S2 | Fixed-Time | Teleport | 3 | 0,000 | 0,000 |
| S2 | Fixed-Time | Gerçekleşen plan değişikliği | 3 | 0,000 | 0,000 |
| S2 | Threshold | Bekleme (sn/araç) | 3 | 60,960 | 1,785 |
| S2 | Threshold | P95 bekleme (sn) | 3 | 106,667 | 3,512 |
| S2 | Threshold | Ana bekleme (sn) | 3 | 67,002 | 3,252 |
| S2 | Threshold | Yan bekleme (sn) | 3 | 41,222 | 3,010 |
| S2 | Threshold | Duran (araç) | 3 | 5,480 | 0,193 |
| S2 | Threshold | Tepe (araç) | 3 | 27,333 | 0,577 |
| S2 | Threshold | Seyahat (sn/araç) | 3 | 124,191 | 2,623 |
| S2 | Threshold | Hız (m/s) | 3 | 2,368 | 0,056 |
| S2 | Threshold | Aktif araç/sa | 3 | 917,333 | 11,547 |
| S2 | Threshold | Tümü araç/sa | 3 | 768,000 | 0,000 |
| S2 | Threshold | Zaman kaybı (sn/araç) | 3 | 78,220 | 2,725 |
| S2 | Threshold | Doluluk (%) | 3 | 12,166 | 0,438 |
| S2 | Threshold | Duruş | 3 | 409,667 | 16,289 |
| S2 | Threshold | CO₂ (kg) | 3 | 64,043 | 1,447 |
| S2 | Threshold | Varan araç | 3 | 256,000 | 0,000 |
| S2 | Threshold | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S2 | Threshold | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S2 | Threshold | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S2 | Threshold | Teleport | 3 | 0,000 | 0,000 |
| S2 | Threshold | Gerçekleşen plan değişikliği | 3 | 7,333 | 1,155 |
| S2 | MADQN | Bekleme (sn/araç) | 3 | 61,728 | 4,353 |
| S2 | MADQN | P95 bekleme (sn) | 3 | 109,000 | 10,440 |
| S2 | MADQN | Ana bekleme (sn) | 3 | 68,439 | 6,331 |
| S2 | MADQN | Yan bekleme (sn) | 3 | 39,806 | 3,400 |
| S2 | MADQN | Duran (araç) | 3 | 5,607 | 0,418 |
| S2 | MADQN | Tepe (araç) | 3 | 27,000 | 1,000 |
| S2 | MADQN | Seyahat (sn/araç) | 3 | 124,934 | 5,458 |
| S2 | MADQN | Hız (m/s) | 3 | 2,331 | 0,132 |
| S2 | MADQN | Aktif araç/sa | 3 | 912,000 | 12,000 |
| S2 | MADQN | Tümü araç/sa | 3 | 768,000 | 0,000 |
| S2 | MADQN | Zaman kaybı (sn/araç) | 3 | 78,979 | 5,676 |
| S2 | MADQN | Doluluk (%) | 3 | 12,009 | 0,658 |
| S2 | MADQN | Duruş | 3 | 420,000 | 27,221 |
| S2 | MADQN | CO₂ (kg) | 3 | 64,183 | 2,815 |
| S2 | MADQN | Varan araç | 3 | 256,000 | 0,000 |
| S2 | MADQN | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S2 | MADQN | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S2 | MADQN | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S2 | MADQN | Teleport | 3 | 0,000 | 0,000 |
| S2 | MADQN | Gerçekleşen plan değişikliği | 3 | 7,333 | 1,155 |
| S2 | QMIX | Bekleme (sn/araç) | 3 | 59,406 | 1,764 |
| S2 | QMIX | P95 bekleme (sn) | 3 | 105,000 | 2,000 |
| S2 | QMIX | Ana bekleme (sn) | 3 | 65,617 | 2,868 |
| S2 | QMIX | Yan bekleme (sn) | 3 | 39,117 | 3,901 |
| S2 | QMIX | Duran (araç) | 3 | 5,382 | 0,276 |
| S2 | QMIX | Tepe (araç) | 3 | 27,333 | 0,577 |
| S2 | QMIX | Seyahat (sn/araç) | 3 | 122,089 | 2,565 |
| S2 | QMIX | Hız (m/s) | 3 | 2,411 | 0,088 |
| S2 | QMIX | Aktif araç/sa | 3 | 917,333 | 11,547 |
| S2 | QMIX | Tümü araç/sa | 3 | 768,000 | 0,000 |
| S2 | QMIX | Zaman kaybı (sn/araç) | 3 | 76,117 | 2,513 |
| S2 | QMIX | Doluluk (%) | 3 | 11,781 | 0,648 |
| S2 | QMIX | Duruş | 3 | 397,667 | 15,885 |
| S2 | QMIX | CO₂ (kg) | 3 | 63,023 | 1,522 |
| S2 | QMIX | Varan araç | 3 | 256,000 | 0,000 |
| S2 | QMIX | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S2 | QMIX | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S2 | QMIX | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S2 | QMIX | Teleport | 3 | 0,000 | 0,000 |
| S2 | QMIX | Gerçekleşen plan değişikliği | 3 | 17,667 | 1,528 |
| S2 | MAPPO | Bekleme (sn/araç) | 3 | 62,409 | 2,596 |
| S2 | MAPPO | P95 bekleme (sn) | 3 | 111,333 | 7,506 |
| S2 | MAPPO | Ana bekleme (sn) | 3 | 69,651 | 4,408 |
| S2 | MAPPO | Yan bekleme (sn) | 3 | 38,750 | 3,338 |
| S2 | MAPPO | Duran (araç) | 3 | 5,637 | 0,238 |
| S2 | MAPPO | Tepe (araç) | 3 | 26,333 | 0,577 |
| S2 | MAPPO | Seyahat (sn/araç) | 3 | 126,057 | 3,417 |
| S2 | MAPPO | Hız (m/s) | 3 | 2,324 | 0,063 |
| S2 | MAPPO | Aktif araç/sa | 3 | 918,667 | 12,858 |
| S2 | MAPPO | Tümü araç/sa | 3 | 768,000 | 0,000 |
| S2 | MAPPO | Zaman kaybı (sn/araç) | 3 | 80,079 | 3,617 |
| S2 | MAPPO | Doluluk (%) | 3 | 12,282 | 0,440 |
| S2 | MAPPO | Duruş | 3 | 422,333 | 29,670 |
| S2 | MAPPO | CO₂ (kg) | 3 | 64,877 | 1,879 |
| S2 | MAPPO | Varan araç | 3 | 256,000 | 0,000 |
| S2 | MAPPO | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S2 | MAPPO | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S2 | MAPPO | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S2 | MAPPO | Teleport | 3 | 0,000 | 0,000 |
| S2 | MAPPO | Gerçekleşen plan değişikliği | 3 | 4,000 | 0,000 |
| S3 | Fixed-Time | Bekleme (sn/araç) | 3 | 64,327 | 1,144 |
| S3 | Fixed-Time | P95 bekleme (sn) | 3 | 115,667 | 4,041 |
| S3 | Fixed-Time | Ana bekleme (sn) | 3 | 73,050 | 0,632 |
| S3 | Fixed-Time | Yan bekleme (sn) | 3 | 43,972 | 3,160 |
| S3 | Fixed-Time | Duran (araç) | 3 | 4,472 | 0,130 |
| S3 | Fixed-Time | Tepe (araç) | 3 | 17,667 | 0,577 |
| S3 | Fixed-Time | Seyahat (sn/araç) | 3 | 124,570 | 1,430 |
| S3 | Fixed-Time | Hız (m/s) | 3 | 2,186 | 0,054 |
| S3 | Fixed-Time | Aktif araç/sa | 3 | 676,000 | 10,583 |
| S3 | Fixed-Time | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S3 | Fixed-Time | Zaman kaybı (sn/araç) | 3 | 81,181 | 1,773 |
| S3 | Fixed-Time | Doluluk (%) | 3 | 10,022 | 0,276 |
| S3 | Fixed-Time | Duruş | 3 | 324,333 | 11,240 |
| S3 | Fixed-Time | CO₂ (kg) | 3 | 50,127 | 0,873 |
| S3 | Fixed-Time | Varan araç | 3 | 200,000 | 0,000 |
| S3 | Fixed-Time | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S3 | Fixed-Time | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S3 | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S3 | Fixed-Time | Teleport | 3 | 0,000 | 0,000 |
| S3 | Fixed-Time | Gerçekleşen plan değişikliği | 3 | 0,000 | 0,000 |
| S3 | Threshold | Bekleme (sn/araç) | 3 | 56,137 | 2,168 |
| S3 | Threshold | P95 bekleme (sn) | 3 | 103,333 | 8,505 |
| S3 | Threshold | Ana bekleme (sn) | 3 | 62,505 | 3,501 |
| S3 | Threshold | Yan bekleme (sn) | 3 | 41,278 | 0,944 |
| S3 | Threshold | Duran (araç) | 3 | 3,925 | 0,212 |
| S3 | Threshold | Tepe (araç) | 3 | 16,000 | 1,732 |
| S3 | Threshold | Seyahat (sn/araç) | 3 | 115,162 | 2,743 |
| S3 | Threshold | Hız (m/s) | 3 | 2,425 | 0,100 |
| S3 | Threshold | Aktif araç/sa | 3 | 689,333 | 4,619 |
| S3 | Threshold | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S3 | Threshold | Zaman kaybı (sn/araç) | 3 | 71,774 | 3,106 |
| S3 | Threshold | Doluluk (%) | 3 | 8,934 | 0,411 |
| S3 | Threshold | Duruş | 3 | 303,667 | 14,154 |
| S3 | Threshold | CO₂ (kg) | 3 | 46,646 | 1,387 |
| S3 | Threshold | Varan araç | 3 | 200,000 | 0,000 |
| S3 | Threshold | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S3 | Threshold | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S3 | Threshold | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S3 | Threshold | Teleport | 3 | 0,000 | 0,000 |
| S3 | Threshold | Gerçekleşen plan değişikliği | 3 | 6,000 | 4,000 |
| S3 | MADQN | Bekleme (sn/araç) | 3 | 53,520 | 1,790 |
| S3 | MADQN | P95 bekleme (sn) | 3 | 98,667 | 3,215 |
| S3 | MADQN | Ana bekleme (sn) | 3 | 60,107 | 2,340 |
| S3 | MADQN | Yan bekleme (sn) | 3 | 38,150 | 3,151 |
| S3 | MADQN | Duran (araç) | 3 | 3,728 | 0,196 |
| S3 | MADQN | Tepe (araç) | 3 | 16,000 | 1,732 |
| S3 | MADQN | Seyahat (sn/araç) | 3 | 112,590 | 1,997 |
| S3 | MADQN | Hız (m/s) | 3 | 2,522 | 0,100 |
| S3 | MADQN | Aktif araç/sa | 3 | 692,000 | 8,000 |
| S3 | MADQN | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S3 | MADQN | Zaman kaybı (sn/araç) | 3 | 69,224 | 2,058 |
| S3 | MADQN | Doluluk (%) | 3 | 8,432 | 0,384 |
| S3 | MADQN | Duruş | 3 | 305,667 | 6,110 |
| S3 | MADQN | CO₂ (kg) | 3 | 45,834 | 0,763 |
| S3 | MADQN | Varan araç | 3 | 200,000 | 0,000 |
| S3 | MADQN | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S3 | MADQN | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S3 | MADQN | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S3 | MADQN | Teleport | 3 | 0,000 | 0,000 |
| S3 | MADQN | Gerçekleşen plan değişikliği | 3 | 7,667 | 1,528 |
| S3 | QMIX | Bekleme (sn/araç) | 3 | 54,205 | 1,031 |
| S3 | QMIX | P95 bekleme (sn) | 3 | 99,667 | 4,509 |
| S3 | QMIX | Ana bekleme (sn) | 3 | 61,202 | 3,065 |
| S3 | QMIX | Yan bekleme (sn) | 3 | 37,878 | 4,009 |
| S3 | QMIX | Duran (araç) | 3 | 3,783 | 0,157 |
| S3 | QMIX | Tepe (araç) | 3 | 16,000 | 1,732 |
| S3 | QMIX | Seyahat (sn/araç) | 3 | 113,045 | 1,546 |
| S3 | QMIX | Hız (m/s) | 3 | 2,505 | 0,078 |
| S3 | QMIX | Aktif araç/sa | 3 | 692,000 | 6,928 |
| S3 | QMIX | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S3 | QMIX | Zaman kaybı (sn/araç) | 3 | 69,658 | 1,878 |
| S3 | QMIX | Doluluk (%) | 3 | 8,552 | 0,303 |
| S3 | QMIX | Duruş | 3 | 297,333 | 9,074 |
| S3 | QMIX | CO₂ (kg) | 3 | 45,928 | 0,929 |
| S3 | QMIX | Varan araç | 3 | 200,000 | 0,000 |
| S3 | QMIX | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S3 | QMIX | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S3 | QMIX | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S3 | QMIX | Teleport | 3 | 0,000 | 0,000 |
| S3 | QMIX | Gerçekleşen plan değişikliği | 3 | 17,333 | 0,577 |
| S3 | MAPPO | Bekleme (sn/araç) | 3 | 54,900 | 1,999 |
| S3 | MAPPO | P95 bekleme (sn) | 3 | 100,000 | 4,359 |
| S3 | MAPPO | Ana bekleme (sn) | 3 | 62,005 | 3,528 |
| S3 | MAPPO | Yan bekleme (sn) | 3 | 38,322 | 3,183 |
| S3 | MAPPO | Duran (araç) | 3 | 3,834 | 0,207 |
| S3 | MAPPO | Tepe (araç) | 3 | 16,000 | 1,732 |
| S3 | MAPPO | Seyahat (sn/araç) | 3 | 113,600 | 2,214 |
| S3 | MAPPO | Hız (m/s) | 3 | 2,481 | 0,099 |
| S3 | MAPPO | Aktif araç/sa | 3 | 686,667 | 4,619 |
| S3 | MAPPO | Tümü araç/sa | 3 | 600,000 | 0,000 |
| S3 | MAPPO | Zaman kaybı (sn/araç) | 3 | 70,210 | 2,408 |
| S3 | MAPPO | Doluluk (%) | 3 | 8,602 | 0,381 |
| S3 | MAPPO | Duruş | 3 | 294,667 | 5,859 |
| S3 | MAPPO | CO₂ (kg) | 3 | 46,057 | 1,028 |
| S3 | MAPPO | Varan araç | 3 | 200,000 | 0,000 |
| S3 | MAPPO | Yola çıkamayan | 3 | 0,000 | 0,000 |
| S3 | MAPPO | Yola çıkıp varamayan | 3 | 0,000 | 0,000 |
| S3 | MAPPO | Tamamlanmayan | 3 | 0,000 | 0,000 |
| S3 | MAPPO | Teleport | 3 | 0,000 | 0,000 |
| S3 | MAPPO | Gerçekleşen plan değişikliği | 3 | 3,000 | 1,000 |

## Eşleştirilmiş farklar

| Senaryo | Yöntem | Referans | Ölçüm | n | Ortalama fark | Yüzde n | Ortalama % |
|---|---|---|---|---|---|---|---|
| S1 | Threshold | Fixed-Time | Bekleme (sn/araç) | 3 | -9,217 | 3 | -14,866 |
| S1 | Threshold | Fixed-Time | Yan bekleme (sn) | 3 | 0,906 | 3 | 2,456 |
| S1 | Threshold | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | Threshold | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S1 | MADQN | Fixed-Time | Bekleme (sn/araç) | 3 | -10,768 | 3 | -17,415 |
| S1 | MADQN | Fixed-Time | Yan bekleme (sn) | 3 | -0,111 | 3 | -0,310 |
| S1 | MADQN | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | MADQN | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S1 | MADQN | Threshold | Bekleme (sn/araç) | 3 | -1,552 | 3 | -2,959 |
| S1 | MADQN | Threshold | Yan bekleme (sn) | 3 | -1,017 | 3 | -2,625 |
| S1 | MADQN | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | MADQN | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S1 | QMIX | Fixed-Time | Bekleme (sn/araç) | 3 | -9,855 | 3 | -15,932 |
| S1 | QMIX | Fixed-Time | Yan bekleme (sn) | 3 | 0,628 | 3 | 1,638 |
| S1 | QMIX | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | QMIX | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S1 | QMIX | Threshold | Bekleme (sn/araç) | 3 | -0,638 | 3 | -1,229 |
| S1 | QMIX | Threshold | Yan bekleme (sn) | 3 | -0,278 | 3 | -0,766 |
| S1 | QMIX | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | QMIX | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S1 | MAPPO | Fixed-Time | Bekleme (sn/araç) | 3 | -10,233 | 3 | -16,539 |
| S1 | MAPPO | Fixed-Time | Yan bekleme (sn) | 3 | -0,578 | 3 | -1,613 |
| S1 | MAPPO | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | MAPPO | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S1 | MAPPO | Threshold | Bekleme (sn/araç) | 3 | -1,017 | 3 | -1,945 |
| S1 | MAPPO | Threshold | Yan bekleme (sn) | 3 | -1,483 | 3 | -3,956 |
| S1 | MAPPO | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S1 | MAPPO | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S2 | Threshold | Fixed-Time | Bekleme (sn/araç) | 3 | -11,068 | 3 | -15,369 |
| S2 | Threshold | Fixed-Time | Yan bekleme (sn) | 3 | -6,206 | 3 | -11,810 |
| S2 | Threshold | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | Threshold | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S2 | MADQN | Fixed-Time | Bekleme (sn/araç) | 3 | -10,299 | 3 | -14,343 |
| S2 | MADQN | Fixed-Time | Yan bekleme (sn) | 3 | -7,622 | 3 | -15,302 |
| S2 | MADQN | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | MADQN | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S2 | MADQN | Threshold | Bekleme (sn/araç) | 3 | 0,768 | 3 | 1,215 |
| S2 | MADQN | Threshold | Yan bekleme (sn) | 3 | -1,417 | 3 | -3,051 |
| S2 | MADQN | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | MADQN | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S2 | QMIX | Fixed-Time | Bekleme (sn/araç) | 3 | -12,621 | 3 | -17,511 |
| S2 | QMIX | Fixed-Time | Yan bekleme (sn) | 3 | -8,311 | 3 | -16,776 |
| S2 | QMIX | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | QMIX | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S2 | QMIX | Threshold | Bekleme (sn/araç) | 3 | -1,553 | 3 | -2,532 |
| S2 | QMIX | Threshold | Yan bekleme (sn) | 3 | -2,106 | 3 | -5,173 |
| S2 | QMIX | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | QMIX | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S2 | MAPPO | Fixed-Time | Bekleme (sn/araç) | 3 | -9,618 | 3 | -13,366 |
| S2 | MAPPO | Fixed-Time | Yan bekleme (sn) | 3 | -8,678 | 3 | -17,480 |
| S2 | MAPPO | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | MAPPO | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S2 | MAPPO | Threshold | Bekleme (sn/araç) | 3 | 1,449 | 3 | 2,370 |
| S2 | MAPPO | Threshold | Yan bekleme (sn) | 3 | -2,472 | 3 | -6,001 |
| S2 | MAPPO | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S2 | MAPPO | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S3 | Threshold | Fixed-Time | Bekleme (sn/araç) | 3 | -8,190 | 3 | -12,744 |
| S3 | Threshold | Fixed-Time | Yan bekleme (sn) | 3 | -2,694 | 3 | -5,757 |
| S3 | Threshold | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | Threshold | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S3 | MADQN | Fixed-Time | Bekleme (sn/araç) | 3 | -10,807 | 3 | -16,808 |
| S3 | MADQN | Fixed-Time | Yan bekleme (sn) | 3 | -5,822 | 3 | -12,975 |
| S3 | MADQN | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | MADQN | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S3 | MADQN | Threshold | Bekleme (sn/araç) | 3 | -2,617 | 3 | -4,584 |
| S3 | MADQN | Threshold | Yan bekleme (sn) | 3 | -3,128 | 3 | -7,644 |
| S3 | MADQN | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | MADQN | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S3 | QMIX | Fixed-Time | Bekleme (sn/araç) | 3 | -10,122 | 3 | -15,736 |
| S3 | QMIX | Fixed-Time | Yan bekleme (sn) | 3 | -6,094 | 3 | -13,348 |
| S3 | QMIX | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | QMIX | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S3 | QMIX | Threshold | Bekleme (sn/araç) | 3 | -1,932 | 3 | -3,386 |
| S3 | QMIX | Threshold | Yan bekleme (sn) | 3 | -3,400 | 3 | -8,353 |
| S3 | QMIX | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | QMIX | Threshold | Teleport | 3 | 0,000 | 0 | — |
| S3 | MAPPO | Fixed-Time | Bekleme (sn/araç) | 3 | -9,427 | 3 | -14,670 |
| S3 | MAPPO | Fixed-Time | Yan bekleme (sn) | 3 | -5,650 | 3 | -12,410 |
| S3 | MAPPO | Fixed-Time | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | MAPPO | Fixed-Time | Teleport | 3 | 0,000 | 0 | — |
| S3 | MAPPO | Threshold | Bekleme (sn/araç) | 3 | -1,237 | 3 | -2,146 |
| S3 | MAPPO | Threshold | Yan bekleme (sn) | 3 | -2,956 | 3 | -7,246 |
| S3 | MAPPO | Threshold | Tamamlanmayan | 3 | 0,000 | 0 | — |
| S3 | MAPPO | Threshold | Teleport | 3 | 0,000 | 0 | — |

Fark yöntem eksi referanstır. Yüzde fark önce eşleştirilmiş tohum bazında hesaplanır. Sıfır referans ve eksik ölçümler için yüzde alanı boştur.
[Tüm eşleştirmeler](paired_runs.csv) ve [eşleştirme özeti](paired_summary.csv)

## Keşifsiz plan seçimleri

| Senaryo | Tohum | Yöntem | Kavşak | Dengeli/ana/yan | Tek plan | Baskın plan payı | Değişim |
|---|---|---|---|---|---|---|---|
| S1 | 101 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S1 | 101 | MADQN | K2 | 1/8/3 | Hayır | 66,667% | 6 |
| S1 | 101 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 3 |
| S1 | 101 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S1 | 101 | QMIX | K2 | 9/3/0 | Hayır | 75,000% | 5 |
| S1 | 101 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S1 | 101 | MAPPO | K1 | 2/0/10 | Hayır | 83,333% | 5 |
| S1 | 101 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S1 | 101 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S1 | 202 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S1 | 202 | MADQN | K2 | 0/10/2 | Hayır | 83,333% | 3 |
| S1 | 202 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S1 | 202 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S1 | 202 | QMIX | K2 | 9/3/0 | Hayır | 75,000% | 5 |
| S1 | 202 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S1 | 202 | MAPPO | K1 | 1/0/11 | Hayır | 91,667% | 3 |
| S1 | 202 | MAPPO | K2 | 7/0/5 | Hayır | 58,333% | 1 |
| S1 | 202 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S1 | 303 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S1 | 303 | MADQN | K2 | 0/10/2 | Hayır | 83,333% | 3 |
| S1 | 303 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S1 | 303 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S1 | 303 | QMIX | K2 | 10/2/0 | Hayır | 83,333% | 3 |
| S1 | 303 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S1 | 303 | MAPPO | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S1 | 303 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S1 | 303 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S2 | 101 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S2 | 101 | MADQN | K2 | 3/7/2 | Hayır | 58,333% | 5 |
| S2 | 101 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S2 | 101 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S2 | 101 | QMIX | K2 | 9/3/0 | Hayır | 75,000% | 5 |
| S2 | 101 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S2 | 101 | MAPPO | K1 | 6/0/6 | Hayır | 50,000% | 3 |
| S2 | 101 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S2 | 101 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S2 | 202 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S2 | 202 | MADQN | K2 | 5/5/2 | Hayır | 41,667% | 5 |
| S2 | 202 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S2 | 202 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S2 | 202 | QMIX | K2 | 9/3/0 | Hayır | 75,000% | 6 |
| S2 | 202 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S2 | 202 | MAPPO | K1 | 5/0/7 | Hayır | 58,333% | 3 |
| S2 | 202 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S2 | 202 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S2 | 303 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S2 | 303 | MADQN | K2 | 0/10/2 | Hayır | 83,333% | 3 |
| S2 | 303 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S2 | 303 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S2 | 303 | QMIX | K2 | 10/2/0 | Hayır | 83,333% | 3 |
| S2 | 303 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S2 | 303 | MAPPO | K1 | 5/0/7 | Hayır | 58,333% | 3 |
| S2 | 303 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S2 | 303 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S3 | 101 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S3 | 101 | MADQN | K2 | 3/7/2 | Hayır | 58,333% | 5 |
| S3 | 101 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 3 |
| S3 | 101 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S3 | 101 | QMIX | K2 | 9/3/0 | Hayır | 75,000% | 5 |
| S3 | 101 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S3 | 101 | MAPPO | K1 | 1/0/11 | Hayır | 91,667% | 3 |
| S3 | 101 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S3 | 101 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S3 | 202 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S3 | 202 | MADQN | K2 | 2/8/2 | Hayır | 66,667% | 5 |
| S3 | 202 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S3 | 202 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S3 | 202 | QMIX | K2 | 10/2/0 | Hayır | 83,333% | 4 |
| S3 | 202 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S3 | 202 | MAPPO | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S3 | 202 | MAPPO | K2 | 7/0/5 | Hayır | 58,333% | 1 |
| S3 | 202 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S3 | 303 | MADQN | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S3 | 303 | MADQN | K2 | 0/10/2 | Hayır | 83,333% | 3 |
| S3 | 303 | MADQN | K3 | 1/11/0 | Hayır | 91,667% | 2 |
| S3 | 303 | QMIX | K1 | 6/0/6 | Hayır | 50,000% | 12 |
| S3 | 303 | QMIX | K2 | 10/2/0 | Hayır | 83,333% | 4 |
| S3 | 303 | QMIX | K3 | 0/12/0 | Evet | 100,000% | 1 |
| S3 | 303 | MAPPO | K1 | 0/0/12 | Evet | 100,000% | 1 |
| S3 | 303 | MAPPO | K2 | 12/0/0 | Evet | 100,000% | 0 |
| S3 | 303 | MAPPO | K3 | 0/12/0 | Evet | 100,000% | 1 |

## Akış performansı

| Senaryo | Yöntem | Ölçüm | n | Ortalama | Örnek SS |
|---|---|---|---|---|---|
| S1 | Fixed-Time | Üretilen kayıt/sn | 3 | 481,658 | 238,492 |
| S1 | Fixed-Time | Son kaynak kaydından Spark çıktısına ortalama (ms) | 3 | 8012,091 | 11958,213 |
| S1 | Fixed-Time | Son kaynak kaydından Spark çıktısına P95 (ms) | 3 | 10965,257 | 15360,833 |
| S1 | Threshold | Üretilen kayıt/sn | 3 | 24,371 | 4,761 |
| S1 | Threshold | Tekil işlenen kayıt/sn (kapalı çevrim) | 3 | 24,394 | 4,770 |
| S1 | Threshold | Kavşak penceresi/sn (kapalı çevrim) | 3 | 2,439 | 0,477 |
| S1 | Threshold | Son kaynak kaydından Spark çıktısına ortalama (ms) | 3 | 1568,473 | 236,143 |
| S1 | Threshold | Son kaynak kaydından Spark çıktısına P95 (ms) | 3 | 2661,228 | 273,114 |
| S1 | Threshold | Son kaynak kaydından karar kabulüne ortalama (ms) | 3 | 1217,342 | 279,079 |
| S1 | Threshold | Son kaynak kaydından karar kabulüne P95 (ms) | 3 | 1397,263 | 240,139 |
| S1 | Threshold | Son kaynak kaydından plan teyidine ortalama (ms) | 3 | 1230,658 | 292,278 |
| S1 | Threshold | Son kaynak kaydından plan teyidine P95 (ms) | 3 | 1405,998 | 226,781 |
| S2 | Fixed-Time | Üretilen kayıt/sn | 3 | 672,028 | 76,912 |
| S2 | Fixed-Time | Son kaynak kaydından Spark çıktısına ortalama (ms) | 3 | 1102,385 | 8,208 |
| S2 | Fixed-Time | Son kaynak kaydından Spark çıktısına P95 (ms) | 3 | 1912,217 | 199,943 |
| S2 | Threshold | Üretilen kayıt/sn | 3 | 27,969 | 0,093 |
| S2 | Threshold | Tekil işlenen kayıt/sn (kapalı çevrim) | 3 | 27,996 | 0,093 |
| S2 | Threshold | Kavşak penceresi/sn (kapalı çevrim) | 3 | 2,800 | 0,009 |
| S2 | Threshold | Son kaynak kaydından Spark çıktısına ortalama (ms) | 3 | 1325,600 | 31,545 |
| S2 | Threshold | Son kaynak kaydından Spark çıktısına P95 (ms) | 3 | 2418,414 | 34,115 |
| S2 | Threshold | Son kaynak kaydından karar kabulüne ortalama (ms) | 3 | 1025,038 | 3,623 |
| S2 | Threshold | Son kaynak kaydından karar kabulüne P95 (ms) | 3 | 1166,726 | 20,787 |
| S2 | Threshold | Son kaynak kaydından plan teyidine ortalama (ms) | 3 | 1027,010 | 18,040 |
| S2 | Threshold | Son kaynak kaydından plan teyidine P95 (ms) | 3 | 1083,539 | 20,189 |
| S3 | Fixed-Time | Üretilen kayıt/sn | 3 | 658,454 | 61,286 |
| S3 | Fixed-Time | Son kaynak kaydından Spark çıktısına ortalama (ms) | 3 | 786,742 | 148,486 |
| S3 | Fixed-Time | Son kaynak kaydından Spark çıktısına P95 (ms) | 3 | 1522,138 | 69,745 |
| S3 | Threshold | Üretilen kayıt/sn | 3 | 27,892 | 0,078 |
| S3 | Threshold | Tekil işlenen kayıt/sn (kapalı çevrim) | 3 | 27,920 | 0,075 |
| S3 | Threshold | Kavşak penceresi/sn (kapalı çevrim) | 3 | 2,792 | 0,008 |
| S3 | Threshold | Son kaynak kaydından Spark çıktısına ortalama (ms) | 3 | 1304,748 | 15,752 |
| S3 | Threshold | Son kaynak kaydından Spark çıktısına P95 (ms) | 3 | 2472,552 | 35,041 |
| S3 | Threshold | Son kaynak kaydından karar kabulüne ortalama (ms) | 3 | 1029,851 | 2,790 |
| S3 | Threshold | Son kaynak kaydından karar kabulüne P95 (ms) | 3 | 1159,680 | 23,724 |
| S3 | Threshold | Son kaynak kaydından plan teyidine ortalama (ms) | 3 | 978,918 | 46,925 |
| S3 | Threshold | Son kaynak kaydından plan teyidine P95 (ms) | 3 | 1027,628 | 74,303 |

Kafka ve Spark ölçümleri iki temel yöntemin akışını kapsar. Üretim hızı üretici çalışma süresine bölünür. Threshold işleme hızları kontrol oturumu süresini kullanır. Spark gecikmesi son kaynak kaydından pencere çıktısına kadar iki sistem saatini kullanır.
Threshold uçtan uca süreleri son kaynak kaydından karar kabulüne, uygulanmış değişimlerde de TraCI teyidine kadar ölçülür. RL doğrudan TraCI kullanır. Akış sütunları bu koşularda boştur.

Bekleme ve seyahat süreleri tamamlanan araçları, emisyon ve duruşlar yola çıkan araçları kapsar. Talep sentetiktir. CO₂ bir SUMO tahminidir. Üç tohumun ortalaması ve örnek standart sapması betimseldir. Tamamlanma ve teleport değerleri beklemeyle birlikte okunmalıdır.

[Koşu CSV](runs.csv) · [Senaryo özeti](summary.csv) · [Aksiyon CSV](actions.csv) · [Tekrarlanabilirlik](reproducibility.json)
