# RELEASE-04 · 2.7.0 yerel sürüm adayı

## Otomatik haftalık takvim adayı

S2 4 Ocak, S3 8 Şubat ve S4 15 Mart 2027 saat 03.00 TR için hazırlandı. S1, S2 ve S3 kapanış kayıtları sırayla işlendiğinde birer Sistem duyurusu göründü. İlk sezonu oynayan hesap için S2, S3 ve S4 duyuruları kapalı kaldı. S3 ve S4 etkinliklerinin haftalık sınırları ile sonraki sezonlarda dönüşleri yerelde denetlendi. [Güncel takvim](season-rotation-and-mail.md)

Güncel kaynak `qa_reports/b271c`. İmzalı AAB `qa_reports/b270/deliverables/GRIDSHARD-2.7.0-20-TAKVIM.aab`, SHA-256 `057a3ddac02da5edb5ced67a7e3eef2d601563eacd88a168588bbd1eff0382d9`. Pakette 2.7.0 (20) kimliği ve yeni dönemler doğrulandı. Canlı sunucu geçişi ve Google Play yüklemesi yapılmadı.

29 Kasım 2026 Sistem kutusu provasında yedi sürüm notu görüldü. 2.5.1, 2.5.0, 2.4.0, 2.3.0, 2.2.1, 2.2.0 ve 2.1.1. Bunların yanında güncel S1 takvim duyurusu var. Takım eşleşmesi ve gelecek sezon ön duyurusu Sistem listesine girmedi. 42 mesaj kutusu ve duyuru testi geçti.

İmzalı paketin istemci dosyalarıyla Chromium'da 320 × 568 Türkçe ve 393 × 852 İngilizce Sistem kutusu doğrulandı. S1 duyurusu ve 2.4.0 güncelleme notu 24 Kasım başlangıcını ve 22 Aralık kapanışını gösteriyor. 22 Aralık 03.00 Türkiye saati provasında ödül tesliminden önce sezon duyurusu görünmedi. Ödül teslimi tamamlandığında yalnız S2 duyurusu açıldı ve 4 Ocak 2027 saat 03.00 başlangıcını gösterdi. Sunucu adayındaki bu düzeltme imzalı AAB'yi değiştirmedi.

## 29 Kasım · Yerel sürüm kabulü

| Kontrol | Sonuç |
| --- | --- |
| LIVE-04 · Devre Seferi | Yeni koşular durdurulduğunda açık koşu dört karşılaşmasını tamamladı. PostgreSQL 16 yedeği boş hedefe geri yüklendi. Hesap, koşu, seçilebilir modül parçası ve alınmış bonus makbuzu korundu. Parça ödülü tek kez yazıldı. Dolu hedef geri yüklemeyi reddetti. |
| CARD-04 · Darbe Muhafızı | S3 kapanış kapısı, S4'te 2.150 kupada ücretsiz edinim ve sonraki sezonda erişim doğrulandı. AAB'de 16 yön mevcut. Sonuç, profil destesi ve takım isteğinde kullanılan kimlik biçimleri aynı görsele çözüldü. |
| Eski istemci ve sürüm geri dönüşü | Web ve Android kökeni taklidinde 14 HTTP senaryosu geçti. 2.6.0 istemcisi 2.7.0 sunucusunda hesabını ve profilini yükledi. 2.6.0 sunucu adayı Darbe Muhafızı ile dokuz S4 kozmetiğini okuyamadığından doğrudan geri dönüş denetimini geçemedi. |
| Android güncellemesi | İnternete kapalı yerel emülatörde 2.6.0 (19) üzerine imzalı 2.7.0 (20) kuruldu. İlk kurulum kaydı korundu. Dikey açılış ekranı çevrimdışı bağlantı için Tekrar Dene gösterdi. AAB ile denenmiş APK'nın 726 istemci dosyası eşleşti. |
| AUDIO-04 · Paket denetimi | AAB'deki 30 OGG/AAC dosyası adayın dosyalarıyla bayt düzeyinde eşleşti ve FFmpeg'de çözüldü. Varlıklar 10.205.480 bayt. En yüksek dosya true peak değeri −11,4 dBFS. |

Devre Seferi için ilk müdahale, mevcut 2.7.0 sunucusunda `liveops_admissions.py --pause pve_expedition` ile yeni koşuları kapatmaktır. Düzeltme sürümü, 2.7.0 verisini ve ödül haklarını okuyabilmelidir. Boş ortama yedekten dönülürse çalışma dizinindeki duraklatma kararı operatör tarafından yeniden uygulanır. PostgreSQL provası bu adımı da doğruladı. [Operasyon rehberi](liveops-release-and-rollback.md)

LIVE-04 ve CARD-04 yerel geliştirme kontrollerini geçti. Ana listedeki kapanışlar 2.6.0'ın RELEASE-03 ve CARD-02 önkoşullarını bekliyor. AUDIO-04 için fiziksel hoparlör/kulaklık karşılaştırması açık. RELEASE-04 için fiziksel cihazda son paket, oyuncuyla sefer dengesi ve yayın günü kontrolleri açık. Bu çalışmada canlı geçiş ve Play yüklemesi yapılmadı.

## İlk adayın yerel prova kaydı

28 Kasım 2026 yerel provası. Takvimdeki yayın hedefi 15 Şubat 2027. S4'ün planlanan açılışı 22 Şubat 2027 saat 03.00, kapanışı 22 Mart 2027 saat 03.00 Türkiye saati. Devre Seferi yeni koşuları 1 Mart saat 03.00'te kapatır. Kazanılmış ödüller alınabilir.

| Kontrol | Yerel sonuç |
| --- | --- |
| Sonraki dönem | S2, S3 ve S4 hazır paketleri önceki dönem kapanışları ayrı ayrı doğrulanarak açıldı. S4 sonrası takvim tekrar etmedi. |
| Sistem mesajları | Tarihli TR/EN ön duyuru 12 Şubat için hazır. Tek seferlik açılış uyarısı onaylandığında kapanıyor ve Sistem mesajı okunabilir kalıyor. Sürüm notu yayın tarihinde, S3 bitişi ve S4 ödül mesajı ise önceki sezonun ödül işlemleri tamamlandığında görünür. |
| Devre Seferi | 24 savaş motoru koşusu, ara kayıt, iki rota, ilk ödül seçimi ve bonus. PostgreSQL yazım hatası, tekrar ve makbuz doğrulaması. Chrome ve WebKit mobil akışı. |
| Darbe Muhafızı | Katalog, dört yetenek kademesi, ücretsiz arena kilidi, 16 görsel ve mobil sesler. Hızlı ve ağır vuruş karşı oyunu testleri. |
| Kozmetik stoğu | Altı oyuncu ve üç takım ödülü, yedi yeni kaynak kaydına tahsis edildi. TR/EN mobil önizleme, sahiplik ve kuşanma doğrulandı. |
| Müzik | Üç özgün beste ve 15 mobil ses kaynağı. Chromium'da codec çözümleme, aynı karşılaşmaya dönüş ve farklı karşılaşmada eser seçimi doğrulandı. Windows WebKit ikilisinde Web Audio bulunmadığından çözümleme atlandı. |
| Android | 2.7.0 / versionCode 20. İmzalı APK ve AAB yerelde üretildi. Dikey başlatma, uygulama kimliği, HTTPS yapılandırması, R8 ve reklam/satın alma izinlerinin bulunmaması doğrulandı. İmzalı APK yerel emülatöre kuruldu ve açıldı. |
| Regresyon | Geliştirme dalında 2.364 sunucu testi ve 821 istemci testi geçti. Ayrı yerel PostgreSQL çalıştırması 18 testi geçti. Adayın ortak modül görseli ve paket kimliği testleri geçti. Aday sunucunun 2.6.0 istemcisini desteklenen sürüm olarak bildirdiği ve aday sefer akışı ayrıca doğrulandı. |

AAB SHA-256 `e631db70e165e0150e5df95dd1961eb8d9a981d72e2c1ffb74204411ae270472`. Yerel teslim `qa_reports/b270/deliverables/GRIDSHARD-2.7.0-20.aab`, sunucu kaynak kopyası `qa_reports/s270`.

Aday, değerlendirilmiş 2.6.0 kaynak kopyası ile 2.7.0 çalışma dalından oluşturulur. Korunan S2 ve S3 kayıtları, yeni bütçe kaynaklarının özetleriyle yeniden doğrulanır. Üretim imzalama komutu hazırlanan kaynakta çalışır. Sürüm kodu 20, önceki imzalı adayın 19 kodunu izleyen yerel seçimdir. Play Console'da kullanılabilirliği yayın gününde doğrulanır.

İlk adayın fiziksel Android kurulum denemesi, cihazın ayrı test APK'sını reddetmesiyle kaldı. Kapı Savunması yerel prototip olarak iki tarayıcıda sınandı.

[Sefer kanıtı](s4-expedition-checkpoints.md) · [Darbe Muhafızı](card-04-release.md) · [Stok ve sanat](art-2.7.0-acceptance.md) · [Aday hazırlığı](../../tools/prepare_s4_candidate.py) · [Android yapılandırması](../../tools/build-android-production.ps1)
