# Kapalı çevrim ölçümleri

Süreler milisaniye. Güvenli sınır beklemesi simülasyon saniyesi. Aynı anda çalışan deneylerin süreleri örtüşür. Hızlar koşu başına hesaplanır.

## Kararlar

| Senaryo | Tohum | Karar | İstek | Değişim | Ret | Zaman aşımı | Güvenli duruş |
|---|---|---|---|---|---|---|---|
| S1 | 101 | 360 | 56 | 12 | 0 | 0 | 0 |
| S1 | 202 | 360 | 73 | 6 | 0 | 0 | 0 |
| S1 | 303 | 360 | 77 | 2 | 0 | 0 | 0 |
| S2 | 101 | 360 | 64 | 8 | 0 | 0 | 0 |
| S2 | 202 | 360 | 69 | 8 | 0 | 0 | 0 |
| S2 | 303 | 360 | 79 | 6 | 0 | 0 | 0 |
| S3 | 101 | 360 | 59 | 10 | 0 | 0 | 0 |
| S3 | 202 | 360 | 75 | 6 | 0 | 0 | 0 |
| S3 | 303 | 360 | 73 | 2 | 0 | 0 | 0 |
| Toplam |  | 3240 | 625 | 60 | 0 | 0 | 0 |

Ret sayısı aynı topic üzerinden okunan diğer koşulara ait iletileri de içerir.

## Gerçek çalışma süresi ve hız

| Senaryo | Tohum | Koşu (sn) | Akış süresi (sn) | Üretilen/sn | Tekil işlenen/sn | Kavşak penceresi/sn |
|---|---|---|---|---|---|---|
| S1 | 101 | 136,703 | 135,516 | 26,565 | 26,596 | 2,660 |
| S1 | 202 | 131,390 | 130,250 | 27,639 | 27,666 | 2,767 |
| S1 | 303 | 191,547 | 190,391 | 18,908 | 18,921 | 1,892 |
| S2 | 101 | 130,656 | 129,204 | 27,863 | 27,890 | 2,789 |
| S2 | 202 | 129,640 | 128,516 | 28,012 | 28,036 | 2,804 |
| S2 | 303 | 129,531 | 128,422 | 28,033 | 28,063 | 2,806 |
| S3 | 101 | 130,219 | 128,969 | 27,914 | 27,941 | 2,794 |
| S3 | 202 | 129,859 | 128,766 | 27,958 | 27,982 | 2,798 |
| S3 | 303 | 130,563 | 129,469 | 27,806 | 27,836 | 2,784 |

## Plan süreleri

| Kavşak | Değişim | fixed (sn) | main (sn) | side (sn) |
|---|---|---|---|---|
| K1 | 20 | 8910 | 1890 | 0 |
| K2 | 12 | 9990 | 810 | 0 |
| K3 | 28 | 3330 | 7470 | 0 |

## Plan değişti

| Ölçüm | n | Negatif | Ortalama | P50 | P95 | P99 |
|---|---|---|---|---|---|---|
| processing_ms | 60 | 1 | 1515,852 | 1604,069 | 2538,039 | 3174,064 |
| decision_ms | 60 | 0 | 3,552 | 3,175 | 6,084 | 8,665 |
| delivery_ms | 60 | 46 | -476,962 | -549,103 | 922,337 | 1063,246 |
| total_ms | 60 | 0 | 1042,687 | 1018,804 | 1467,392 | 1576,379 |
| from_first_ms | 60 | 0 | 1084,688 | 1056,154 | 1565,522 | 1651,205 |
| monotonic_ms | 60 | 0 | 1042,200 | 1016,000 | 1469,000 | 1578,000 |
| application_ms | 60 | 0 | 1049,169 | 1024,767 | 1478,180 | 1586,529 |
| verification_ms | 60 | 0 | 0,600 | 0,540 | 1,146 | 1,311 |
| verified_total_ms | 60 | 0 | 1049,769 | 1025,318 | 1479,140 | 1587,067 |
| safe_wait_s | 60 | 0 | 1,000 | 1,000 | 1,000 | 1,000 |

## Plan değişmedi

| Ölçüm | n | Negatif | Ortalama | P50 | P95 | P99 |
|---|---|---|---|---|---|---|
| processing_ms | 3180 | 23 | 1397,414 | 1407,064 | 2530,358 | 2942,731 |
| decision_ms | 3180 | 0 | 3,867 | 3,557 | 7,041 | 9,572 |
| delivery_ms | 3180 | 1962 | -309,871 | -309,654 | 842,367 | 1003,436 |
| total_ms | 3180 | 0 | 1091,650 | 1032,758 | 1527,833 | 1653,148 |
| from_first_ms | 3180 | 0 | 1131,589 | 1074,198 | 1568,201 | 1695,815 |
| monotonic_ms | 3180 | 0 | 1091,604 | 1031,000 | 1531,000 | 1656,000 |

İşleme ve iletim iki farklı sistem saatine dayanır. Negatif fark saat kaymasına işaret eder. Ham farklar korunur. Bu durumda tek yönlü iletim güvenilir değildir. total_ms ve verified_total_ms kaynak ile alıcıdaki aynı saati kullanır.
