# Haftalık etkinlik takvimi ve sezon kapanışları

Sezonlar 28 gün sürer. S1'den sonra 13 gün, daha sonraki geçişlerde 7 gün ara vardır. Bütün sınırlar Türkiye saatiyle 03.00.

| Sezon | Planlanan açılış | Kapanış | Ara |
| --- | --- | --- | --- |
| S1 | 24 Kasım 2026 | 22 Aralık 2026 | 13 gün |
| S2 | 4 Ocak 2027 | 1 Şubat 2027 | 7 gün |
| S3 | 8 Şubat 2027 | 8 Mart 2027 | 7 gün |
| S4 | 15 Mart 2027 | 12 Nisan 2027 | 7 gün |
| S5 | 19 Nisan 2027 | 17 Mayıs 2027 | 7 gün |
| S6 | 24 Mayıs 2027 | 21 Haziran 2027 | Sonraki takvimde |

Arka plan görevi, oyuncu çevrimdışı olsa da kapanış sıralamasını kesinleştirir, kazanılmış ödülleri mesaj kutusuna yazar ve kalıcı kapanış kaydını oluşturur. Sistem mesajı yalnız kapanış tarihi ile teslim kaydı doğrulandıktan sonra görünür. Oyuncunun ödülü kendisinin toplamış olması gerekmez. Duyuru sabit kimliğiyle okunma ve silinme durumunu korur. Hazır bir sonraki sezon için ayrı duyuru metni hazırlanmadıysa sunucu onaylı ödül listesinden TR/EN metni üretir.

Sezon başlangıcı, yayınlanmış sezon tarihi ile önceki sezonun kapanış kaydını birlikte kontrol eder. İlk sezon oynanırken yüklenen 2.7.0'da S2, S3 ve S4 sezon mesajları kendi kapanış sırasını bekler. 2.8.0 adayında S5 duyurusu S4 ödüllerinin teslim kaydı ile açılır. Uygulama sürüm notu ayrı bir kayıttır.

| Etkinlik | İlk pencere | Dönüş penceresi |
| --- | --- | --- |
| Rastgele Deste | S3 ilk hafta, 8–15 Şubat 2027 | S5 üçüncü hafta, 3–10 Mayıs 2027 |
| Devre Seferi | S4 ilk hafta, 15–22 Mart 2027 | S6 üçüncü hafta, 7–14 Haziran 2027 |
| Akım Fırtınası | S5 ilk hafta, 19–26 Nisan 2027 | S7 ilk hafta |
| Ayna Devre | S6 ilk hafta, 24–31 Mayıs 2027 | S8 ilk hafta |
| Kapı Savunması | S6 ikinci hafta, 31 Mayıs–7 Haziran 2027 | S8 ikinci hafta |

Sunucu etkinliği onaylı sezon numarası ve haftasından hesaplar. Bir haftanın sonunda yeni girişler kapanır. Başlamış savaşlar, sefer kayıtları ve elde edilmiş ödüller korunur. Rastgele Deste'nin bir galibiyet ödülü hakkı UTC gününe bağlıdır. Devre Seferi'nin ilk ve tekrar ödül kayıtları korunur. Yeni ödül havuzu ilgili yayın planında bütçelenir.

Akım Fırtınası, Ayna Devre ve Kapı Savunması'nın haftaları ayrıldı. Kapı Savunması'nın canlı kabulünde koleksiyondan deste seçimi, beklenen zorluk, bağlantı sonrası devam, sıralama ve ödül teslimi var. Hazır etkinlikler onaylı sezon takvimine göre açılır. S7 ve S8 tekrarları sezon haftasına bağlandı. Kesin tarihler bu sezonların yayın takvimi hazırlanırken düşer.

Her yeni etkinliğin sürüm planında ilk haftası ve dönüş sezonu bulunur. Takvim aracı ilk haftayı sürüm briefiyle karşılaştırır. Aynı hafta tek etkinlik ayrılır. Mevcut plan her etkinliğin ilk açılışından sonra bir sezon ara veriyor. Etkinlik kurallarını, ödül bütçesini ve mobil kabulü tamamlayınca takvim kaydı hazır durumuna alınır.

[Takvim verisi](release_calendar_v1.json) · [Haftalık slotlar](../../server/data/weekly_events_v1.json) · [S4 hazırlığı](../../tools/prepare_s4_candidate.py) · [S5 hazırlığı](../../tools/prepare_s5_candidate.py)
