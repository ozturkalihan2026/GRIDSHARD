# Haftalık etkinlik takvimi ve sezon kapanışları

Sezonlar 28 gün sürer. S1’den sonra 13 gün, S2–S5 kapanışlarından sonra 7 gün, S6’dan sonra 14 gün ara vardır. Bütün sınırlar Türkiye saatiyle 03.00.

| Sezon | Planlanan açılış | Kapanış | Ara |
| --- | --- | --- | --- |
| S1 | 24 Kasım 2026 | 22 Aralık 2026 | 13 gün |
| S2 | 4 Ocak 2027 | 1 Şubat 2027 | 7 gün |
| S3 | 8 Şubat 2027 | 8 Mart 2027 | 7 gün |
| S4 | 15 Mart 2027 | 12 Nisan 2027 | 7 gün |
| S5 | 19 Nisan 2027 | 17 Mayıs 2027 | 7 gün |
| S6 | 24 Mayıs 2027 | 21 Haziran 2027 | 21 Haziran–5 Temmuz 2027 · 14 gün |
| S7 | 5 Temmuz 2027 | 2 Ağustos 2027 | Sonraki takvimde |

S7 açılışı için S6 kapanış ödüllerinin teslim kaydı ve S7 içerik onayı gerekir. 2.9.0 kaynak adayı, S6 kapanışından sonra bekleme ekranında 5 Temmuz tarihini gösterir. S7’nin 2.10.0 ve üzeri açılış profili, Akım Fırtınası’nı ilk haftada, Kırılma Noktası’nı ikinci haftada ve Takım İkmali hafta sonunu üçüncü haftada doğrular. Ayrıca sezon yolu, lider panosu, takım turnuvası ve dört haftalık bireysel turnuvanın ödül kayıtları ile onaylı ekonomi denetlenir.

S7–S12 için [devam eden etkinlik rotasyonu](releases-2.10-to-2.15.md#etkinlik-takvimi--s7s12) ve [sezon ile turnuva ödülleri](s7-s12-event-and-reward-design.md) altı sürümlük planın parçasıdır.

Arka plan görevi, oyuncu çevrimdışı olsa da kapanış sıralamasını kesinleştirir, kazanılmış ödülleri mesaj kutusuna yazar ve kalıcı kapanış kaydını oluşturur. Sistem mesajı yalnız kapanış tarihi ile teslim kaydı doğrulandıktan sonra görünür. Oyuncunun ödülü kendisinin toplamış olması gerekmez. Duyuru sabit kimliğiyle okunma ve silinme durumunu korur. Hazır bir sonraki sezon için ayrı duyuru metni hazırlanmadıysa sunucu onaylı ödül listesinden TR/EN metni üretir.

Sezon başlangıcı, yayınlanmış sezon tarihi ile önceki sezonun kapanış kaydını birlikte kontrol eder. İlk sezon oynanırken yüklenen 2.7.0'da S2, S3 ve S4 sezon mesajları kendi kapanış sırasını bekler. 2.8.0 adayında S5 duyurusu S4 ödüllerinin teslim kaydı ile açılır. Uygulama sürüm notu ayrı bir kayıttır.

## 2.9.0 etkinlik takvimi

Tablo Etkinlikler bölümünün altı kartını kapsar. Turnuvalar, Günlük Meta ve sürekli ilerleme özellikleri sayıya dahil edilmez. Bütün başlangıç ve bitişler Türkiye saatiyle 03.00’dır. Başlangıç anı dahildir. Bitiş anında yeni giriş kapanır.

| Sezon | Etkinlik | Açılış | Kapanış | Durum |
| --- | --- | --- | --- | --- |
| S1 | Rastgele Deste | 8 Aralık 2026 | 15 Aralık 2026 | Takvime bağlı |
| S1 | Devre Seferi | 15 Aralık 2026 | 22 Aralık 2026 | Takvime bağlı |
| S2 | Akım Fırtınası | 11 Ocak 2027 | 18 Ocak 2027 | Takvime bağlı |
| S2 | Rastgele Deste | 25 Ocak 2027 | 1 Şubat 2027 | Takvime bağlı |
| S3 | Rastgele Deste | 8 Şubat 2027 | 15 Şubat 2027 | Takvime bağlı |
| S3 | Devre Seferi | 22 Şubat 2027 | 1 Mart 2027 | Takvime bağlı |
| S4 | Devre Seferi | 15 Mart 2027 | 22 Mart 2027 | Takvime bağlı |
| S4 | Akım Fırtınası | 29 Mart 2027 | 5 Nisan 2027 | Takvime bağlı |
| S5 | Takım İkmali | 19 Nisan 2027 | 17 Mayıs 2027 | Sezon boyunca |
| S5 | Akım Fırtınası | 19 Nisan 2027 | 26 Nisan 2027 | Takvime bağlı |
| S5 | Rastgele Deste | 3 Mayıs 2027 | 10 Mayıs 2027 | Takvime bağlı |
| S6 | Ayna Devre | 24 Mayıs 2027 | 31 Mayıs 2027 | Takvime bağlı |
| S6 | Kapı Savunması | 31 Mayıs 2027 | 7 Haziran 2027 | Takvime bağlı |
| S6 | Devre Seferi | 7 Haziran 2027 | 14 Haziran 2027 | Takvime bağlı |

| Sezon | Hazır etkinlik sayısı | Aynı anda en fazla |
| --- | --- | --- |
| S1–S4 | Sezon başına 2 | 1 |
| S5 | 3 | 2 |
| S6 | 3 | 1 |

S5’te 19–26 Nisan arasında Takım İkmali ile Akım Fırtınası, 3–10 Mayıs arasında Takım İkmali ile Rastgele Deste birlikte açıktır. 26 Nisan–3 Mayıs ve 10–17 Mayıs aralığında yalnız Takım İkmali açıktır. S6’da Ayna Devre, Kapı Savunması ve Devre Seferi ardışık haftalarda açılır. S1–S4 pencereleri, güncel sunucu takviminin ilgili haftalarda devrede olmasına bağlıdır.

Tablodaki etkinlik pencerelerinin dışında ve sezon geçiş aralarında yeni etkinlik girişi kapalıdır. S7’nin ilk haftası Akım Fırtınası’na, S8’in ilk ve ikinci haftaları Ayna Devre ile Kapı Savunması’na ayrıldı. Kesin dönüş tarihleri ilgili sezonun takvimi yayımlandığında kartta görünür.

Sunucu etkinliği onaylı sezon numarası ve haftasından hesaplar. Bir haftanın sonunda yeni girişler kapanır. Başlamış savaşlar, sefer kayıtları ve elde edilmiş ödüller korunur. Rastgele Deste'nin bir galibiyet ödülü hakkı UTC gününe bağlıdır. Devre Seferi'nin ilk ve tekrar ödül kayıtları korunur. Yeni ödül havuzu ilgili yayın planında bütçelenir.

### 2.9.0 etkinlik ödülleri

| Etkinlik | Kazanma koşulu | Ödül |
| --- | --- | --- |
| Rastgele Deste | Günün ilk galibiyeti | 30 Devre Kredisi ve 3 Akı |
| Akım Fırtınası | Günün ilk galibiyeti | 45 Devre Kredisi veya 5 Akı |
| Ayna Devre | Pencerenin ilk galibiyeti | Seçilen rol için nadirliğe göre modül parçası, yaygın modülde 15 |
| Devre Seferi | İlk final, tekrar ve bonus durak hedefleri | İlk finalde nadirliğe göre 30/15/6/3 parça, tekrarda 30 ve bonusta 60 Devre Kredisi |
| Takım İkmali | Takım hedefi ve kişisel katkı | Takım sayfasından 120 Devre Kredisi ve 9 Akı |
| Kapı Savunması | Haftada birer kez 10 imha, 60 ve 90 aktif saniye | Sırasıyla 60 kredi ve 6 Akı, 45 kredi ve 4 Akı, 75 kredi ve 6 Akı |

Kazanılmış ödül hakları kayıtlı içerikleriyle teslim edilir.

Sürüm planlarında ayrılan etkinlik haftaları korunur. Ek pencereler aynı etkinliği başka sezonlarda oynatabilir. Haftalık pencereler kendi aralarında çakışmaz. Sezon boyunca süren Takım İkmali bir haftalık etkinlikle birlikte çalışabilir.

[Takvim verisi](release_calendar_v1.json) · [Haftalık slotlar](../../server/data/weekly_events_v1.json) · [S4 hazırlığı](../../tools/prepare_s4_candidate.py) · [S5 hazırlığı](../../tools/prepare_s5_candidate.py) · [S6 hazırlığı](../../tools/prepare_s6_candidate.py) · [S7–S8 pilot önerileri](post-290-liveops-plan.md)
