# 25.12.2026 teknik teslim denetimi

| İster | Durum | Kanıt |
|---|---|---|
| OSM gerçek ağ ve üç bağlantılı sinyal | Tamamlandı | SUMO 1.29.0 ağ SHA-256 arşivle eşleşti; gerçek kavşak ve sinyal testleri geçti. |
| Normal / yoğun / kapasite azalması | Tamamlandı | S1–S3 yapılandırmaları ve gerçek SUMO testleri. |
| SUMO, TraCI, Kafka, Spark Structured Streaming | Tamamlandı | 120 sn canlı Threshold çalışması, 362/362 Kafka onayı. |
| Fixed-Time ve Threshold | Tamamlandı | 18 ana koşu, aynı girdiler; 83 otomatik test. |
| Ayrı karar servisi, hysteresis, güvenli geçiş | Tamamlandı | Policy ve gerçek sinyal testleri; kısa kontrolde 36 karar, 1 plan değişimi, 0 ret / zaman aşımı / fail-safe. |
| ClickHouse / Grafana | Tamamlandı | Compose servisleri healthy; final-v1 sorgusunda her yönteme 9 satır. |
| Compose ve modüler mimari | Tamamlandı | Compose config başarılı; 7 sürekli servis healthy, topics çıkış kodu 0. |
| Üç tohum ve 45 eşleştirilmiş koşu | Tamamlandı | 45 benzersiz koşu, dokuz eşleştirilmiş girdi grubu; 366 kritik dosya özeti doğrulandı. |
| Trafik ve sistem gecikmesi | Tamamlandı | CSV, kontrol raporu, negatif tek yönlü saat farklarının açıklaması. |
| MADQN, QMIX, MAPPO | Tamamlandı | 3 ZIP ağırlığı SHA-256 ve yerel model ile eşleşti; üçü CPU üzerinde yüklendi. |
| PyTorch olmadan ana yöntemler | Tamamlandı | Torch içe aktarımı engellenerek Fixed-Time ve canlı Threshold çalıştırıldı. |
| Temiz kurulum | Kısmen doğrulandı | Sabitlenmiş bağımlılıklar, göreli yollar ve belgeler kontrol edildi; farklı bilgisayarda sıfırdan kurulum yapılmadı. |
| Arşiv kaynak sürümü birebir eşleşmesi | Doğrulanamadı | 57 kaynak SHA-256 kaydından 53 eşleşti. pilot.py, rl/env.py, rl/evaluate.py, rl/final_experiment.py farklı; deney kayıtları değiştirilmedi. |
| Akademik DOCX ve PDF | Tamamlandı | Yazar, ders, tarih, gerçek 45 koşu, sınırlamalar ve üç tamamlanmamış girişim dahil. |

## Testler

- İlk sandbox koşusunda TraCI localhost erişimi WinError 10013 ile engellendi, bu koşu durduruldu. Gerekli erişimle yeniden koşuldu: 83 test, 148,727 sn, OK.
- 30 sn Fixed-Time ve 3B HTTP/telemetri kontrolü geçti. PyTorch içe aktarımı engellendi.
- 120 sn Threshold canlı testinde 36 karar, 1 gerçekleşen güvenli değişim, 0 zaman aşımı; 362/362 Kafka onayı. PyTorch içe aktarımı engellendi.
- ClickHouse final-v1 sorgusu: fixed 9, threshold 9, madqn 9, qmix 9, mappo 9. Grafana ve diğer sürekli servisler healthy.
- 45 nihai koşu toplam 9.840 planlanan ve varan araç, 0 teleport, 0 tamamlanmayan. 3 eski tamamlanmamış girişim arşivde korunur (S1/101, iki karar zaman aşımı ve nedeni belirlenemeyen bir eksik kayıt).
- Nihai deney ve eğitim yeniden çalıştırılmadı. Mevcut Docker volume ve deney çıktıları silinmedi.
- Çevrimdışı Chrome WebGL testi: yerel HTTP varlıkları ile sahne çizildi, 0:30 telemetri karesi görüntülendi, tarayıcı sayfa hatası oluşmadı.
