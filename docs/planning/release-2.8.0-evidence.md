# 2.8.0 (21) yerel sürüm adayı

29 Kasım 2026. Sunucu adayı `qa_reports/s528r`. Güncel imzalı AAB `deliverables/2.8.0/fener-guncel/GRIDSHARD-2.8.0-21.aab`, SHA-256 `1a3e3a23b9eac7ff497ca92a4106762d03092354e6c875b3982a29ade0e9f27b`. Android paket adı `com.gridshardgame.app`. AAB imzası, yapısı ve dikey ekran ayarı doğrulandı. R8 denetiminde reklam ve ödeme bileşenleri hariç tutuldu. APK ve AAB içinde Fener'in 16 yönü ile AAC ve OGG sesi bulundu. İlk fiziksel testten önceki adayın özeti `12902b67fde99225c53932759484c6b5dc709cf3cda422aede53ce7d7541e8ad`.

| Kontrol | Yerel sonuç |
| --- | --- |
| Sezon kapısı | Takvim provasında S5, S4 kapanış ve ödül kaydını bekledi. Kapanış kaydı sonrası tarihli Türkçe ve İngilizce duyuru, Sezon 5 başlangıcı ve ödülleri doğru sırayla açıldı. S2–S5 kaynak bütçeleri ve S5 görev, yol ve turnuva stoku doğrulandı. |
| Akım Fırtınası | 320 px Türkçe uyarı ve 393 px İngilizce dalga. İlk günlük galibiyette, haftanın sınırını geçen maçın 30 kredi seçimi bir kez alındı ve yeniden girişte tekrar sunulmadı. PostgreSQL'de yazım hatası ve sunucu yeniden başlatma sonrasında da aynı hak korundu. |
| Takım İkmali | İlk katkı anında takım hedefi 5–32 arası sabitlenir. Günde bir, sezonda en fazla yedi katkı. Takım ortak hedefi ve en az iki kişisel katkı ile 80 Devre Kredisi ve 6 Akı. Takım değiştirme, tekrar sonuç, sezon bitişi ve mahsup makbuzu doğrulandı. |
| Onarım Ustalığı | Üç hedefin profil kartı mobil tarayıcıda açıldı. Sunucu başarımı maç olaylarından hesaplar. Kalıcı ödül 120 Devre Kredisi ve 6 Akı. İlk ücretsiz sıfırlama hakkı önce kullanılır. Ardından kazanılmış kupon bir sıfırlamanın Akı bedelini karşılar. |
| Toparlanma Feneri | Motorda en yaralı modülü seçme, eşzamanlı kayıpta tek tetik ve EMP karşı oyunu geçti. Aday katalogda S5'te 3.150 kupada ücretsiz edinim. Kart, sonuç, profil ve takım isteği aynı görsel kaydını kullanıyor. |
| Kozmetik | Altı oyuncu, üç takım öğesi. Türkçe ve İngilizce 320/393 px, kilitli önizleme ve gerçek sezon tarihinde ödül kaynağı kontrolü geçti. |
| Savaş sunumu | Mevcut mobil Chromium kare bütçesi testi geçti. Ölçümde yedi modül ile 2.213 kare, 50 ms üstü üç kare aralığı görüldü. |
| Android güncellemesi | Çevrimdışı emülatörde 2.7.0 (20) üzerine imzalı 2.8.0 (21) kuruldu. İlk kurulum kaydı korundu, dikey açılış Tekrar Dene ekranına ulaştı. AAB ve APK'daki 756 istemci dosyası eşleşti. Açılış ve Ayarlar sürüm metni 2.8.0. Fener'in iki ses biçimi FFmpeg ile çözüldü. |
| Regresyon | 2.382 sunucu ve 823 istemci testi geçti. PostgreSQL grubunda 21 test geçti. 2.7.0 ve 2.8.0 arasında 14 HTTP uyumluluk senaryosu çalıştırıldı. 2.8.0 verisinin doğrudan 2.7.0'a döndürülmesi güvenli kabul edilmedi. |
| İki istemcili PvP | 2.8.0 adayında mobil Chromium ile arkadaş savaşı, sunucu sonucu, yeniden bağlanma ve rövanşı kapsayan üç test geçti. |

## Ek kabul provası

- Takım İkmali gerçek PostgreSQL'de denendi. Tamamlanan maçın yazımında hata oluşturulduğunda katkı ve cüzdan geri alındı. Kalıcı maç kaydı yeniden işlendi. Aynı gün biten ikinci maç katkıyı çoğaltmadı. Sezon kapandıktan sonra iki eşzamanlı istek aynı makbuzu döndürdü ve cüzdana toplam 80 Devre Kredisi ile 6 Akı yazıldı. Başka hesap ödülü alamadı. Yedek ve geri yükleme dahil PostgreSQL grubunda 22 test geçti. [Kalıcılık ve eşzamanlı teslim](../../server/tests/test_postgres_persistent_operations.py)
- 2.6.0 ile gelen Rastgele Deste akışı 2.8.0 dalında 320 px Türkçe ve 393 px İngilizce yeniden geçti. Sunucunun altı farklı kartı, savaşta CAN kaybı ve kayıtlı desteyle ödülsüz prova doğrulandı.
- Son 2.8.0 üretim imajı yerel PostgreSQL ve Redis ile açıldı. Hesap oluşturma, yeniden başlatma ve bakım imajıyla boş veritabanına geri yükleme sonrasında aynı profil doğrulandı. Caddy ayar doğrulaması geçti.
- Fiziksel Android'de ayrı `com.gridshard.review280` test APK'sı kuruldu. Misafir girişinden sonra Fener hazır destede ve gerçek Akım Fırtınası savaşında görüldü. Sunucu bir onarım darbesinde 44 CAN yenilediğini kaydetti. İlk prova sonrası iki notalı sesi yaklaşık 7 dB öne aldık. Fiziksel ekranda düşen modülün hücresinden onarım alan modüle giden hat, yeşil halka ve artı işareti doğrulandı. Son AAB ve üretim APK'sının 756 istemci dosyası eşleşti. Telefon APK'sıyla 755 dosya, Fener'in iki ses biçimi dahil, aynı baytlara sahip. Son istemci testlerinde 824 test geçti. [Cihaz prova sunucusu](../../tools/run_s5_android_test.py)
- Fener'in on altı yönündeki şeffaf kenarlar daraltıldı ve tüm ayaklar aynı taban çizgisine yerleşti. 320 ve 393 px’de savaş rafı ve saha görüntüsü kontrol edildi. Fener hücreye ortalandı ve tabanı CAN çubuğunun yaklaşık 1,2 px üzerinde kaldı. Mobil profiller, takım istekleri, büyük kart ve savaş sonucu testleri geçti. Güncel imzalı AAB ve üretim APK'sındaki on altı yönün dosya özetleri kaynakla eşleşti. Bu son görsel düzeltmeye ait test APK'sı hazır, fiziksel kurulumda USB cihazı görünmedi. [Arayüz testi](../../e2e/release221-social.spec.js)
- Komşu kart karşılaştırmasında Fener'in görünür genişliği %84,4'ten %92,2'ye çıktı. Fener karenin %47,3'ünü, Onarım %48,1'ini, EMP %51,2'sini dolduruyor. Profil amblem kutuları kareye alındı. Savaş rafında Fener ve diğer beş görselin kutuları 393 px ekranda 39 × 48 px eşitlendi. Saha ayak çizgisi her yönde korundu. Gölgelerin okunabilirliği için uygulanan görsel ayarın hem rafta hem sahada etkin olduğu doğrulandı.

### 30 Kasım 2026 sürüm geçişi provası

- `f627c5b6` kaynak ağacından ve mühürlü S4 adayından `qa_reports/revalidated-280` yeniden hazırlandı. S2–S5 ödül bütçeleri, S4 kapanış kapısı, tarihli duyuru, S5 takvimi ve Fener'in 3.150 kupadaki ücretsiz edinimi doğrulandı. İncelenen sunucu ve istemci dosyaları, takvimler ve iki mobil ses biçimi ile on altı yön görseli imzalı adayın kaynak kopyasıyla eşleşti.
- Arşivdeki üretim 2.5.2 kaynağı ve yeni 2.8.0 adayı arasında izole web ve Android protokolüyle 14 HTTP senaryosu geçti. 2.5.2 istemcisi yeni sunucuda açıldı. 2.8.0 istemcisi eski 2.5.2 sunucusunda beklenen sürüm engelini aldı. Bu ikiliyle dağıtımda önce sunucu güncellenmeli.
- İzole JSON denemesinde 2.5.2'de oluşturulan hesap ve günlük ödül kaydı, uygulamanın normal oturum açılışıyla 2.8.0'da yüklendi. Mevcut oturum, profil adı, deste, ses ayarları, cüzdan ve ödül makbuzu korundu. Aynı talep aynı makbuzu döndürdü. Başka bir talep kimliğiyle aynı ödül tekrar alınamadı.

## Takvim

Sezon 5, 19 Nisan 2027 saat 03.00 Türkiye saatiyle açılır ve 17 Mayıs 03.00'te kapanır. Akım Fırtınası ilk hafta 19–26 Nisan, Rastgele Deste üçüncü hafta 3–10 Mayıs. Planlanan paket teslim tarihi 15 Mart 2027. [Haftalık takvim](season-rotation-and-mail.md)

## Akım Fırtınası denge provası

Karşılaştırmada her koşul için üç farklı yapay zekâ hamle aralığıyla tekrarlanan sekiz çalışma kullanıldı. Süre üst sınırı 180 saniye. Bitiş sayıları, sınırda tamamlanmayan savaşları da gösterir. Sık ve tekrarlayan dalgalar iki destede üst sınıra ulaştığı için iki dalga seçildi.

| Sınanan deste | Medyan süre, normal / fırtına | Yüksek maliyetli deste galibiyeti | Tamamlanan maç |
| --- | --- | --- | --- |
| Kuşatma | 93 / 98,2 sn | 0 / 0 | 8 / 8 |
| Ray Topu | 115,9 / 135,4 sn | 8 / 6 | 8 / 6 |
| Füze | 139 / 173,1 sn | 8 / 8 | 8 / 8 |

Ray Topu örneğinde iki maç sınırda tamamlanmadı. Uzun karşılaştırmada arşivdeki 2.6.0 sunucusunun kendi Rastgele Deste kuralları ve imzalı 2.8.0 adayına karşılık gelen sunucu kaynağı kullanıldı. Her satırda 24 eşit seviyeli AI maçı ve 10 dakikalık ölçüm sınırı var. Maliyeti farklı destelerde daha pahalı olan destenin galibiyeti ölçüldü.

| Yerel karşılaştırma | Medyan süre | Tamamlanan maç | Yüksek maliyetli deste galibiyeti |
| --- | --- | --- | --- |
| Arşiv 2.6.0 Rastgele Deste | 331,35 sn | 14/24 | 3/18 |
| 2.8.0 aynı desteler, fırtınasız | 448,25 sn | 12/24 | 0/18 |
| 2.8.0 aynı desteler, Akım Fırtınası | 447,65 sn | 12/24 | 0/18 |

Eşleştirilmiş 2.8.0 provasında fırtına medyanı 0,60 saniye azalttı. Bitiş ve maliyetli deste galibiyet sayısı aynı kaldı. 2.6.0 ile olan fark başka deste dağılımını da içeriyor. 2.8.0'da iki koşulda da 12 maç ölçüm sınırına ulaştı. Gerçek oyuncu süreleri pilot açıldığında ölçülecek. Yeni girişler kapanırken başlamış maçları ve kazanılan ödülleri korumak için `current_storm` giriş anahtarı kullanılır. [Simülasyon aracı](../../tools/check_current_storm_balance.py) · [Durdurma ve geri dönüş](liveops-release-and-rollback.md)

## 1 Aralık 2026 canlı sunucu geçişi

- Frankfurt EC2 örneğinin kimliği AWS konsoluyla üretim operasyon
  kaydında ve sunucu içindeki EC2 kimlik belgesinde eşleşti. Bu adresin
  SSH anahtarı ayrı bir yerel kayıtta kullanıldı. İstanbul saati 21.16'da
  dış HTTPS 2.8.0 ve sağlıklı PostgreSQL ile Redis yanıtını verdi.
- Kullanılmayan derleme önbelleği temizlendi. 2.1.1 ve 2.2.0 bakım
  imajları, Docker arşivindeki etiketleri ve SHA-256 doğrulandıktan
  sonra diskte yer açmak için sunucudan çıkarıldı. Arşiv
  `qa_reports/ops-280-20261201/historical-maintenance-images.tar.gz`.
  Geçiş sonrası boş alan 1,1 GB.
- Aktif maç ve soket sayısı sıfırken PostgreSQL dökümü ve çalışma zamanı
  yedeği alındı. Depolanan veri ve göç tabloları, yedek içeriği ve
  özetleri doğrulandı. Yedek ve canlı PostgreSQL'de 71 profil, 71 kimlik
  ve 15 şema göç kaydı eşleşti. Yedek
  `/var/backups/gridshard-production/20261201-before-280`.
  Canlı imaj `gridshard:2.8.0-20261201`. Geçiş öncesi yedek ve
  canlı imaj özeti sunucuda `/opt/gridshard/operations/280-20261201/deployment-success.json`.
- Web açılışı 2.8.0 ve giriş betiği HTTPS 200. Arşivdeki 2.5.2 ve
  2.8.0 istemcisinin açılış kodu canlı sağlık yanıtını kabul etti.
  Sezon 1 ve takım turnuvası açık, 24 modül var. Sonraki sezonlar ve
  Akım Fırtınası henüz kapalı. Sezon 2, Sezon 1 ödül kapanışından sonra
  4 Ocak 2027 03.00 Türkiye saatinde açılmak üzere hazır.
- Geçiş sonrasında 336,55 saniyede 23 dış HTTPS sağlık kontrolü geçti.
  PostgreSQL profil ve telemetri, Redis ve işçi sahipliği tüm
  ölçümlerde hazırdı. Yerel kayıt
  `qa_reports/ops-280-20261201/public-health-soak.ndjson`.

## Android yayını ve saha takibi

1 Aralık 2026'da imzalı paket yeniden üretildi. SHA-256, 29 Kasım
adayına eşit. Android sürüm kodu 21, paket kimliği, dikey ekran, imza
ve reklam/ödeme izinlerinin çıkarılması doğrulandı. Google Play paketi
işledi ve Üretim kanalına `21 (2.8.0)` adıyla Türkçe ve İngilizce notlu
taslak olarak kaydetti. Kullanıcı 1 Aralık'ta tam dağıtım için incelemeye
gönderdi. İnceleme sonrasında Play Console, Üretim kanalındaki
`21 (2.8.0)` sürümünün 1 Aralık 22.08'de Google Play'de kullanıma sunulduğunu
gösterdi.

29 Kasım 2026'da GRIDSHARD'ın Play Console paket geçmişinde `21` araması boş döndü. O tarihte Üretim kanalında 2.5.2 (18) vardı.

2.8.0 geliştirmesi kapatıldı. Cihaz ve sezon gözlemleri aşağıdaki
başlıklarla takip edilir.

| Takip konusu | Kontrol |
| --- | --- |
| LIVE-05 · Takım İkmali | Yerel katkı ve ödül akışı geçti. 2.6.0 etkinlik kabulüne bağlı. |
| CARD-05 · Toparlanma Feneri | Yerel motor, ücretsiz edinim, 16 yön ve ses paketi geçti. Test APK'sında cihazda oyun akışı çalıştı. Akustik dinleme, gerçek oyuncu denge kontrolü ve Darbe Muhafızı'nın önceki kabulü bekliyor. |
| RELEASE-05 · 2.8.0 yayın kabulü | Play Üretim dağıtımı, sunucu geçişi ve ilk sağlık izlemi geçti. Önceki sürümün saha kabulü, Play imzalı üretim paketiyle fiziksel cihaz ve sezon açılışı gözlemi bekliyor. |

REWARD-05 içindeki 2.8.0 kuponu yerelde hazır. Üst görevde ayrı Laboratuvar lisansı pilotu açık.

[Toparlanma Feneri](card-05-release.md) · [Sezon 5 sanat stoğu](season-5-art-manifest.md) · [Yeniden Kurulum Kuponu](utility-reward-entitlements.md)
