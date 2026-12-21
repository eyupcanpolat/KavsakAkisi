# Berlin koridoru değerlendirmesi

21 Aralık 2026 tarihinde `outputs/experiments/run_ws81epcx` altında 101, 202 ve 303 tohumlarıyla kaydedildi. 18 koşuda 64.800 ham kayıt, 6.480 tam pencere ve 3.240 kontrol iletisi Kafka üzerinden tekrar okunarak sınandı. Sabit koşulara karar gelmedi. Her çiftin başlangıç fazları, olay kayıtları ve girdi özetleri eşleşti. Raporlama kodu ilk altı koşudan sonra yeniden yüklendi ve aynı manifest ile kalan 12 koşuya devam edildi.

Tüm senaryolarda ortalama bekleme, seyahat süresi, kuyruk ve CO₂ azaldı. Aktif talep dönemindeki varış hızı yükseldi. Tüm dönem varış hızı aynı kaldı. Hiçbir değerlendirme koşusunda side etkinleşmedi. Uzun bekleme korumasının etkisi bu sonuçlardan ayrı ölçülemez. Üç tohum ve sentetik talep saha başarısını kanıtlamaz.

## Ek kabul testleri

Ana değerlendirme sonrası servis kapanışında Kafka grubundan ayrılma ve tüm partition'lar devralındığında hazır olma denetimi eklendi. İlk yan yol denemesinde K3 yanıtı gecikmiş ve koşu zaman aşımına uğramıştı. Düzeltme sonrası kesinti testinde servis kapalıyken 8 saniye sonunda kontrol başarısız kaydedildi. Yeniden hazır olduğunda 409 tohumuyla 339 ham kayıt ve son kısa pencere dahil 36 pencere doğrulandı. K1 son 23 saniyeyi side planında geçirdi. Bu deneme aşağıdaki ortalamalara dahil değildir.

# Sabit ve eşik tabanlı kontrol

Yalnız aynı girdilerle tamamlanan çiftler. Fark, eşik ortalaması eksi sabit ortalaması.
Talep sentetiktir. CO₂ model tahminidir. Trafik süreleri simülasyon saniyesidir.

## S1

| Ölçüm | Çift | Sabit | Eşik | Fark |
|---|---|---|---|---|
| Bekleme (sn/araç) | 3 | 61,860 | 52,643 | -9,217 |
| Seyahat (sn/araç) | 3 | 120,735 | 110,122 | -10,613 |
| Zaman kaybı (sn/araç) | 3 | 77,332 | 66,739 | -10,594 |
| Duran (araç) | 3 | 4,281 | 3,674 | -0,607 |
| Tepe (araç) | 3 | 18,667 | 16,667 | -2,000 |
| Hız (m/s) | 3 | 2,287 | 2,576 | 0,289 |
| Doluluk (%) | 3 | 9,568 | 8,361 | -1,207 |
| Aktif araç/sa | 3 | 674,667 | 688,000 | 13,333 |
| Tümü araç/sa | 3 | 600,000 | 600,000 | 0,000 |
| Duruş | 3 | 307,000 | 276,667 | -30,333 |
| CO₂ (kg) | 3 | 48,763 | 44,885 | -3,878 |
| Varan araç | 3 | 200,000 | 200,000 | 0,000 |
| Tamamlanmayan | 3 | 0,000 | 0,000 | 0,000 |
| Teleport | 3 | 0,000 | 0,000 | 0,000 |
| Plan değişimi | 3 | 0,000 | 6,667 | 6,667 |

## S2

| Ölçüm | Çift | Sabit | Eşik | Fark |
|---|---|---|---|---|
| Bekleme (sn/araç) | 3 | 72,027 | 60,960 | -11,068 |
| Seyahat (sn/araç) | 3 | 136,874 | 124,191 | -12,682 |
| Zaman kaybı (sn/araç) | 3 | 90,899 | 78,220 | -12,679 |
| Duran (araç) | 3 | 6,492 | 5,480 | -1,012 |
| Tepe (araç) | 3 | 28,000 | 27,333 | -0,667 |
| Hız (m/s) | 3 | 2,073 | 2,368 | 0,295 |
| Doluluk (%) | 3 | 14,021 | 12,166 | -1,855 |
| Aktif araç/sa | 3 | 900,000 | 917,333 | 17,333 |
| Tümü araç/sa | 3 | 768,000 | 768,000 | 0,000 |
| Duruş | 3 | 461,000 | 409,667 | -51,333 |
| CO₂ (kg) | 3 | 69,829 | 64,043 | -5,786 |
| Varan araç | 3 | 256,000 | 256,000 | 0,000 |
| Tamamlanmayan | 3 | 0,000 | 0,000 | 0,000 |
| Teleport | 3 | 0,000 | 0,000 | 0,000 |
| Plan değişimi | 3 | 0,000 | 7,333 | 7,333 |

## S3

| Ölçüm | Çift | Sabit | Eşik | Fark |
|---|---|---|---|---|
| Bekleme (sn/araç) | 3 | 64,327 | 56,137 | -8,190 |
| Seyahat (sn/araç) | 3 | 124,570 | 115,162 | -9,408 |
| Zaman kaybı (sn/araç) | 3 | 81,181 | 71,774 | -9,407 |
| Duran (araç) | 3 | 4,472 | 3,925 | -0,546 |
| Tepe (araç) | 3 | 17,667 | 16,000 | -1,667 |
| Hız (m/s) | 3 | 2,186 | 2,425 | 0,239 |
| Doluluk (%) | 3 | 10,022 | 8,934 | -1,088 |
| Aktif araç/sa | 3 | 676,000 | 689,333 | 13,333 |
| Tümü araç/sa | 3 | 600,000 | 600,000 | 0,000 |
| Duruş | 3 | 324,333 | 303,667 | -20,667 |
| CO₂ (kg) | 3 | 50,127 | 46,646 | -3,481 |
| Varan araç | 3 | 200,000 | 200,000 | 0,000 |
| Tamamlanmayan | 3 | 0,000 | 0,000 | 0,000 |
| Teleport | 3 | 0,000 | 0,000 | 0,000 |
| Plan değişimi | 3 | 0,000 | 6,000 | 6,000 |

# Kapalı çevrim ölçümleri

Süreler milisaniye. Güvenli sınır beklemesi simülasyon saniyesi. Aynı anda çalışan deneylerin süreleri örtüşür. Hızlar koşu başına hesaplanır.

## Kararlar

| Senaryo | Tohum | Karar | İstek | Değişim | Ret | Zaman aşımı | Güvenli duruş |
|---|---|---|---|---|---|---|---|
| S1 | 101 | 360 | 56 | 12 | 715 | 0 | 0 |
| S2 | 101 | 360 | 64 | 8 | 718 | 0 | 0 |
| S3 | 101 | 360 | 59 | 10 | 720 | 0 | 0 |
| S1 | 202 | 360 | 73 | 6 | 1794 | 0 | 0 |
| S2 | 202 | 360 | 69 | 8 | 1796 | 0 | 0 |
| S3 | 202 | 360 | 75 | 6 | 1799 | 0 | 0 |
| S1 | 303 | 360 | 77 | 2 | 1797 | 0 | 0 |
| S2 | 303 | 360 | 79 | 6 | 1798 | 0 | 0 |
| S3 | 303 | 360 | 73 | 2 | 1800 | 0 | 0 |
| Toplam |  | 3240 | 625 | 60 | 12937 | 0 | 0 |

Ret sayısı aynı topic üzerinden okunan diğer koşulara ait iletileri de içerir.

## Gerçek çalışma süresi ve hız

| Senaryo | Tohum | Akış süresi (sn) | Üretilen/sn | Tekil işlenen/sn | Kavşak penceresi/sn |
|---|---|---|---|---|---|
| S1 | 101 | 239,344 | 15,041 | 15,055 | 1,505 |
| S2 | 101 | 239,844 | 15,010 | 15,022 | 1,502 |
| S3 | 101 | 237,344 | 15,168 | 15,187 | 1,519 |
| S1 | 202 | 241,625 | 14,899 | 14,915 | 1,492 |
| S2 | 202 | 241,782 | 14,889 | 14,901 | 1,490 |
| S3 | 202 | 241,078 | 14,933 | 14,946 | 1,495 |
| S1 | 303 | 242,438 | 14,849 | 14,868 | 1,487 |
| S2 | 303 | 240,953 | 14,941 | 14,949 | 1,495 |
| S3 | 303 | 241,312 | 14,918 | 14,930 | 1,493 |

## Plan süreleri

| Kavşak | Değişim | fixed (sn) | main (sn) | side (sn) |
|---|---|---|---|---|
| K1 | 20 | 8910 | 1890 | 0 |
| K2 | 12 | 9990 | 810 | 0 |
| K3 | 28 | 3330 | 7470 | 0 |

## Plan değişti

| Ölçüm | n | Negatif | Ortalama | P50 | P95 | P99 |
|---|---|---|---|---|---|---|
| processing_ms | 60 | 0 | 1891,231 | 1768,928 | 2687,763 | 2694,871 |
| decision_ms | 60 | 0 | 19,566 | 15,996 | 43,945 | 63,192 |
| delivery_ms | 60 | 12 | 42,547 | 62,712 | 91,327 | 109,363 |
| total_ms | 60 | 0 | 1953,512 | 1808,431 | 2725,790 | 2744,039 |
| from_first_ms | 60 | 0 | 2043,291 | 1905,292 | 2832,083 | 2840,924 |
| application_ms | 60 | 0 | 1973,276 | 1824,272 | 2743,689 | 2752,401 |
| verification_ms | 60 | 0 | 2,036 | 1,687 | 4,759 | 5,550 |
| verified_total_ms | 60 | 0 | 1975,312 | 1825,363 | 2744,797 | 2754,417 |
| safe_wait_s | 60 | 0 | 1,000 | 1,000 | 1,000 | 1,000 |

## Plan değişmedi

| Ölçüm | n | Negatif | Ortalama | P50 | P95 | P99 |
|---|---|---|---|---|---|---|
| processing_ms | 3180 | 0 | 1845,629 | 1710,571 | 2226,012 | 3788,077 |
| decision_ms | 3180 | 0 | 21,991 | 19,256 | 47,550 | 58,485 |
| delivery_ms | 3180 | 938 | 27,286 | 41,992 | 92,372 | 99,927 |
| total_ms | 3180 | 0 | 1895,142 | 1760,589 | 2325,845 | 3955,886 |
| from_first_ms | 3180 | 0 | 1980,111 | 1842,241 | 2465,056 | 4029,230 |

İşleme ve iletim iki farklı sistem saatine dayanır. Negatif fark saat kaymasına işaret eder. Ham farklar korunur. Bu durumda tek yönlü iletim güvenilir değildir. total_ms ve verified_total_ms kaynak ile alıcıdaki aynı saati kullanır.

## Kafka ve TraCI kanıtı

Aşağıdaki mesaj doğrudan traffic.control üzerinden okundu. S1, 101, K3 için 181. saniyede main geri okundu. Faz 0, süre 28 saniye, sonraki geçiş 208. saniye, durum `GGrrrrgGGgrGGggGrGrGrr`. Geri okuma 2026-12-21T16:43:42.110773+00:00 anında tamamlandı.

```json
{
  "schema_version": 1,
  "run_id": "66cbab9b6d1a4cd089dd270d1b94d88b",
  "scenario": "S1",
  "seed": 101,
  "junction_id": "K3",
  "control_method": "threshold",
  "current_plan": "fixed",
  "first_produced_at_utc": "2026-12-21T16:43:40.244798+00:00",
  "last_produced_at_utc": "2026-12-21T16:43:40.300555+00:00",
  "processed_at_utc": "2026-12-21T16:43:42.009182+00:00",
  "decision_id": "66cbab9b6d1a4cd089dd270d1b94d88b:K3:170:180:threshold",
  "source_metric_id": "66cbab9b6d1a4cd089dd270d1b94d88b:K3:170:180",
  "source_window_start_s": 170,
  "source_window_end_s": 180,
  "requested_plan": "main",
  "traffic_level": "HIGH",
  "decision_type": "CHANGE_PLAN",
  "reason": "high_main",
  "candidate": "main",
  "consecutive": 5,
  "levels": {
    "main_reverse": "HIGH",
    "studio": "LOW",
    "main_forward": "HIGH"
  },
  "scores": {
    "main_reverse": 1,
    "studio": 0.0,
    "main_forward": 1
  },
  "approaches": {
    "main_reverse": {
      "sample_count": 10,
      "mean_queue": 5.2,
      "max_queue": 6,
      "mean_waiting": 74.9,
      "mean_waiting_per_vehicle": 12.483333333333333,
      "mean_speed": 0.15049085422873348,
      "mean_occupancy": 60.90133982947624,
      "mean_vehicles": 6.0,
      "lane_count": 2,
      "length_m": 49.26
    },
    "studio": {
      "sample_count": 10,
      "mean_queue": 0.0,
      "max_queue": 0,
      "mean_waiting": 0.0,
      "mean_waiting_per_vehicle": null,
      "mean_speed": null,
      "mean_occupancy": 0.0,
      "mean_vehicles": 0.0,
      "lane_count": 2,
      "length_m": 37.06
    },
    "main_forward": {
      "sample_count": 10,
      "mean_queue": 8.0,
      "max_queue": 8,
      "mean_waiting": 363.0,
      "mean_waiting_per_vehicle": 45.375,
      "mean_speed": 0.0,
      "mean_occupancy": 24.5188181929631,
      "mean_vehicles": 8.0,
      "lane_count": 2,
      "length_m": 163.14
    },
    "main_reverse_exit": {
      "sample_count": 10,
      "mean_queue": 0.0,
      "max_queue": 0,
      "mean_waiting": 0.0,
      "mean_waiting_per_vehicle": null,
      "mean_speed": null,
      "mean_occupancy": 0.0,
      "mean_vehicles": 0.0,
      "lane_count": 2,
      "length_m": 31.74
    }
  },
  "decision_at_utc": "2026-12-21T16:43:42.012746+00:00",
  "expires_at_utc": "2026-12-21T16:44:12.012746+00:00"
}
```
