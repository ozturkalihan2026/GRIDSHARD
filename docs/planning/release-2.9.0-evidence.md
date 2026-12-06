# GRIDSHARD 2.9.0 (23) · yayın kaydı

4 Aralık 2026. Kaynak tabanı Google Play’de yayımlanmış 2.8.1 (22). Android uygulamasının paket adı ve mevcut yükleme anahtarı kullanıldı. Aday bağımsız çalışma dizininde hazırlandı. Sezon pencereleri 03.00 TRT’de değişir. [Aday hazırlama aracı](../../tools/prepare_s6_candidate.py)

## Teslim edilen içerik

- **Ayna Devre.** 24–31 Mayıs 2027 için sunucu takvimi. Dengeli AI ile aynı altı modül, eşit seviye ve ücretsiz tekrar. İlk çekirdek yıkımı galibiyetinde saldırı, savunma veya taktik rolünden bir modül parçası ödülü. Bir sezon penceresinde tek hak. Başlamış maç, pencere kapanınca da ödüle hak kazanabilir. [Etkinlik](../../server/app/mirror_circuit_event.py)
- **Eşik Siperi.** Arena 10 ve 3.650 zirve kupasıyla ücretsiz kalıcı edinim. On altı yön, kalkan efekti ve özgün mobil ses. İngilizce savaş rafındaki adı Threshold Bulwark. [Modül kartı](card-06-release.md)
- **Sezon 6 stoğu.** Üç oyuncu çerçevesi, üç profil zemini, üç takım öğesi ve yedi dönem ödül kaynağı. Sezon 5’in ödül kapanış kaydı sonrası TR/EN Sistem duyurusu. [Ödül stoğu](season-6-art-manifest.md)
- **Telefon provasındaki düzeltmeler.** En üstte Günlük Meta bilgi kartı, turnuvalar ve altı ayrı etkinlik sayfası. Takım İkmali deste önizlemesi, Ayna Devre’de maçın sunucu destesinin rafta kullanımı, Akım Fırtınası’nın iki savaş alanındaki dalga göstergeleri ve Eşik Siperi’nin yeni boyalı atlası.
- **Kapı Savunması.** 31 Mayıs–7 Haziran 2027’de açılır. Her iki saniyede savunmalar bir hücre ilerler ve güncel savunma seviyesinde rastgele bir modül gelir. Beş imhada savunma seviyesi artar. Oyuncuya her maç altı farklı rastgele Sv.1 saldırı modülü verilir. Modüller devrede, raftaki Akım bedeliyle birleştirilerek yükseltilir. 20 aktif saniyede bir güçlendirme çıkar. 10 imha, 60 ve 90 aktif saniye hedefleri, koşu bittiğinde etkinlik haftası başına ayrı ödül verir.
- **Günün Koşusu.** Kapı Savunması açıkken günlük eşit koşullar ve dayanma sıralaması açılır. 03.00 TRT kapanışında ilk üç hesaba 150, 100 ve 75 Devre Kredisi, birinciye Kapı Nöbetçisi rozeti Mesaj Kutusu üzerinden verilir.
- **Arena hazırlığı ve etkinlik takvimi.** Takım İkmali’nden Arena’ya geçişte seçilen altı modül üstte, katalog ayrı bölümde ve Savaş düğmesi altta görünür. Sezon 1–6 takviminde her sezona en az iki ayrı oynanabilir etkinlik ayrıldı. Kart tarihleri ve sunucu kabulü aynı takvimi kullanır. Turnuva kartlarında ayrı arka plan, amblem, dönem ve ayrıntılara giden tek düğme var. [Takvim ve tarih aralıkları](season-rotation-and-mail.md#290-etkinlik-takvimi)

## Yeniden paketleme kabulü

- Takım İkmali’nin Arena girişi doğrudan AI rakibi açar. İlk maç eğitiminin 15 saniyelik beklemesi bu girişte uygulanmaz. Sonuç ve ödül ekranından sonra Takım İkmali’ne dönülür. Tarayıcı provasındaki iki galibiyet aynı UTC gününde tek katkı verdi.
- Takım profili ortak hedefi, kişisel katkıyı ve ödül simgelerini gösterir. Yeni tamamlanan hedeflerde, katkı yapan her oyuncu takım sayfasından 120 Devre Kredisi ve 9 Akı alabilir. Altı etkinliğin güncel ödülleri ve korunmuş hak kuralları takvimde kayıtlıdır. [Etkinlik ödülleri](season-rotation-and-mail.md#290-etkinlik-ödülleri)
- Kapı Savunması dahil 14 etkinlik penceresinin açılış ve kapanışları 234 zaman noktasında doğrulandı. Her sezonda en az iki etkinlik ve aynı anda en çok iki etkinlik açılır.
- PC önizlemesinde 500 kredilik haftalık modül parçası teklifi ile 1.500’er kredilik Tersane ve Atölye setleri gösterilir. Canlı mağaza kataloğunda üç teklif de taslaktır.
- Aday kaynağında 2.9.0 kimliği, iki dilli ön duyuru ve sezon geçişleri doğrulandı. Android APK ve AAB yeniden imzalandı. Bundletool, paket adı ve sürüm kodunu doğruladı. AAB yükleme sertifikası 2.8.1 ile eşleşti. Etkinlik düzeni ve yeni Eşik Siperi görseli doğrudan AAB içeriğinde doğrulandı.
- Güncel kaynakla 14 HTTP uyumluluk senaryosu, 2.407 sunucu testi ve istemci testleri geçen sonuç verdi. İzole PostgreSQL 16’da 23 yedekleme, geri yükleme ve kalıcı işlem testi geçti. 105 ortam bağımlı sunucu testi genel koşuda atlandı.
- Güncel paket kaynağında Android Chromium ile Ayna Devre’nin eşit destesi ve pencere kapanışından sonra tek ödül makbuzu yeniden doğrulandı.
- İzole Android öykünücüsünde imzalı 2.8.1 (22) üzerine 2.9.0 (23) kuruldu. Android uygulama kimliği ve ilk kurulum zamanı korundu. Son imzalı APK ayrıca çevrimdışı soğuk açılışı tamamladı.

## 3 Aralık adayının provaları

- Android AAB imzalandı. R8, uygulama sürümü, altı yerel entegrasyon ve reklam içermeyen paket denetimi geçti. AAB sertifikası 2.8.1 ile eşleşti ve `bundletool` 2.9.0 (23) kimliğini doğruladı. İmzalı APK Android öykünücüsüne yüklendi ve çevrimdışı soğuk açılışı tamamladı.
- 2.8.1 ve 2.9.0 kaynaklarıyla 14 gerçek HTTP uyumluluk senaryosu geçti. Aday sunucu eski istemcileri açtı. 2.8.1 sunucusunun 2.9.0 istemcisine sürüm engeli uyguladığı doğrulandı.
- Mobil Chromium’da 320 px Türkçe etkinlikten gerçek maç açıldı. 393 px İngilizce maç sonucunda üç ödül seçeneği, pencere kapanışından sonra teslim ve aynı istek için aynı makbuz doğrulandı.
- İzole PostgreSQL 16’da 34 işlem testi geçti. Ayna Devre’de yarıda kesilen kayıt geri alındı, terminal sonuç yeniden işlendi ve iki eşzamanlı seçim isteği tek ödül verdi.
- Sezon provası S2–S5 sürekliliği, S5 kapanış kapısı, Ayna Devre’nin ilk haftası, üçüncü hafta Devre Seferi, modül açılış eşiği ve yeni kozmetik tahsislerini doğruladı.
- Sunucu regresyonunda 2.407 test geçti, 105 ortam bağımlı senaryo atlandı. İstemci ve web derleme sözleşmeleri geçti. Dört mobil tarayıcı senaryosu, kilitli önizleme ve üç yeni görünümün kuşanılıp ziyaretçi tarafından görülmesini doğruladı.

## 5 Aralık sezon geçişi provası

- İmzalı 2.9.0 (23) adayının sunucu kaynağıyla 1–6. sezonların kapanışları yeniden doğrulandı. Dördüncü sezon 12 Nisan 2027’de kapandı ve beşinci sezon 19 Nisan’da açıldı. Beşinci sezon 17 Mayıs’ta kapandı ve altıncı sezon 24 Mayıs’ta açıldı. Her iki provada da yedi günlük arada sezonlu arena ve takvimli etkinlikler kapalı kaldı. Açılışlar önceki sezonun ödül kapanış kaydını bekledi. Saatler Türkiye saatiyle 03.00.
- İki çevrimdışı test hesabı için kapanış ödülleri Mesaj Kutusuna ulaştı. Yeniden çalıştırma aynı ödülü ikinci kez vermedi. Ayrı yerel PostgreSQL veritabanında kapanışın yeniden denenmesi, eşzamanlı işlemler, ödül çakışması ve yedekten geri yükleme testleri geçti.

## 6 Aralık 2026 canlı geçişi ve Google Play gönderimi

- Canlı sunucu ve web istemcisi `3ca2387` kaynak commit’iyle 2.9.0’a geçti. Sunucu, istemci, PostgreSQL/Redis, tarayıcı ve kaynak paketleme işleri GitHub CI’da geçti. [GitHub CI](https://github.com/ozturkalihan2026/GRIDSHARD/actions/runs/47531630376)
- Geçiş yedeği izole PostgreSQL’e geri yüklendi. 76 profil, 76 kimlik ve 15 şema göç kaydı eşleşti. Üretim, geçiş sonrasındaki 5 dakika 36 saniyede 23 HTTPS sağlık kontrolünü geçti. Sezon 1 ve takım turnuvası açıktı. Canlı sağlık yanıtı 2.8.1 ve 2.9.0 istemcilerinin açılış kontrollerini geçti.
- `com.gridshardgame.app` kimlikli imzalı AAB’nin sürüm kodu 23. Yükleme sertifikası 2.8.1 ile eşleşti. AAB SHA-256 özeti `8ff86bee50f4e680997aba8260230b2ec973e41eb303417ebe43899a3ae50a84`.
- `23 (2.9.0)` sürümü Türkçe ve İngilizce notlarla Google Play Üretim kanalına %100 dağıtım için gönderildi. Play Console durumu **İncelenmekte olan değişiklikler**. Yönetilen yayınlama kapalı, onay sonrası dağıtım otomatik. Console yerel hata ayıklama sembolleri için bir uyarı gösterdi. [Google Play mağaza sayfası](https://play.google.com/store/apps/details?id=com.gridshardgame.app)

## Açık kabul işleri

- Play’de kullanılabilirlik görüldüğünde fiziksel Android’de 2.8.1’den 2.9.0’a mağaza güncellemesiyle hesap, deste ve bakiye korunumu ile maç ödülünün tek teslimi doğrulanacak.
- Sezon 1’in 22 Aralık 2026 saat 03.00 TRT’deki canlı kapanışı ve ödül teslimi, ardından Sezon 2’nin 4 Ocak 2027 saat 03.00 TRT’de açılışı izlenecek. [Sezon takvimi](season-rotation-and-mail.md)
- Draft Arena için gerçek oyuncu havuzu, eşleşme beklemesi ve kopma ölçümü bekliyor. [2.9.0 kapsamı](releases/2.9.0.md)
