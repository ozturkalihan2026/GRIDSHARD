# 2.6.0 yayın adayı ve S3 kabulü

27 Kasım 2026. Plan, 18 Ocak 2027 Android yayını ve 25 Ocak 2027 saat 03.00 TRT S3 başlangıcını hedefliyor. S3 ve iki turnuva, yedi gözden geçirilmiş ödül kaynağı ile S2 kapanış kayıtlarına bağlı.

- [x] Yedi Devre Deneyi gerçek savaş motoruyla çözüldü. Yanlış kart, boşta bekleme ve zaman sınırı kontrolleri geçti. Yedinci gün sonunda hesap başına 140 kredi ile 14 Akı tavanı doğrulandı.
- [x] Kalkan probleminin ilk ödül makbuzu, keşif günlüğü ve ödülsüz deste denemesi gerçek yerel HTTP akışı üzerinden doğrulandı. Kayıt hatası, iki eşzamanlı sonuç, çevrimdışı dönüş ve gün değişimi test edildi.
- [x] S3 altı oyuncu kozmetiği, üç takım öğesi ve dört haftanın ödül tahsisleri denetlendi. Üç kaynak haftasında toplam 7.140 kredi, 525 Akı ve 215 hedefli modül parçası var. Kaynak haftalarında Seri Top, Bariyer ve Ray Topu parçaları verilir.
- [x] Simülasyonda mühürlenmiş S2/S3 takvimi ile S2 kapanış kaydı oluşana kadar S3 kapalı kaldı. S3 açıldığında 1.300 kupa ücretsiz Kor Fırlatıcı edinimi, bitişten sonra sahipliğin korunması ve sonraki dönemin kapalı kalması doğrulandı.
- [x] S3 Sistem mesajı sunucu takvimine ve S2 ödüllerinin kalıcı kapanış kaydına bağlandı. Geçiş duyurusu, ödüller mesaj kutusuna yazıldıktan sonra S2’nin bittiğini bildirir. İçerikte S3’ün 25 Ocak 2027 saat 03.00 TRT başlangıcı ve dört ödül kaynağının özeti yer alır.
- [x] Dosyada imzalı, portre, reklam ve ödeme bileşenleri çıkarılmış 2.6.0 Android adayı hazır. Pakette 16 Kor Fırlatıcı yönü, iki yeni ses ve bunların dört mobil türevi var.
- [x] Kor Fırlatıcı, 30 modüllü yoğun sahnede 600 simülasyon saniyesinde 2.004 atış ve 1.000 yanma tiki üretti. Android boyutlu Chromium penceresinde gerçek zamanlı beş dakikada 30 modül görünür kaldı, savaş bağlantısı ve atış/isabet sesleri sürdü. En uzun gözlenen kare aralığı 493 ms.
- [x] Kor Fırlatıcı görseli, oyuncunun kendi ve ziyaret ettiği profil destelerinde, takım istek seçicisi ve açık istek listesinde, maç sonu katkı satırında ve büyük kartta doğrulandı. Chromium masaüstü ve Android öykünmesinde aynı boyalı WebP yüklendi. Eski adla gelen kayıtlar ile koleksiyon yüklenmeden gelen takım istekleri sabit modül kimliğini kullanır. [Ekran regresyonu](../../e2e/release221-social.spec.js)
- [x] Adayın AAB imzası ve yapısı doğrulandı. İlk imzalı 2.6.0 (19) derlemesinin APK'sı, ağ erişimi kapalı yerel Android emülatöründe soğuk açılışı tamamladı.
- [x] İzole PostgreSQL 16’da 63 sunucu kontrolü geçti. Gerçek `pg_dump` ve `pg_restore` provasında profil, bekleyen savaş sonucu, ödül hakkı ve kurulum kimliği korundu. Önceki şemadan gelen yedek, ödül tablosu göçünden sonra da oyuncu verisini korudu. [Yedek ve geri yükleme testleri](../../server/tests/test_server_backup.py)
- [x] Gerçek PostgreSQL işleminde Devre Deneyi makbuzu ve cüzdan birlikte geri alındı. Sonraki başarı 20 kredi ve 2 Akı verdi. Bellek önbelleği temizlendikten sonra aynı isteğin tekrarı, aynı makbuzu döndürdü ve cüzdanı korudu. [Kalıcılık testi](../../server/tests/test_postgres_persistent_operations.py)
- [x] Hazırlanan gerçek 2.6.0 ve 2.5.2 kaynaklarıyla web ve Android kökeni taklidinde 14 HTTP senaryosu doğrulandı. 12 senaryoda açılış ve profil yükleme geçti. Mevcut 2.5.2’nin iki reddi sürüm politikasıyla eşleşti. 2.6.0’ı açıkça kabul eden yerel geri dönüş kopyasında 14 açılışın tamamı geçti. [Uyumluluk aracı](../../tools/verify_client_compatibility.py)
- [ ] Son Android cihazında ses dengesi ve Kor Fırlatıcı’nın uzun maç davranışı.
- [ ] 18 Ocak hedefiyle 2.6.0 sunucu geçişinin doğrulanması ve ardından Android dağıtımı.
- [ ] Gerçek S2 kapanış ve ödül kayıtlarının 25 Ocak’ta doğrulanması ve ardından S3 açılışı.
- [ ] Canlıda S2 ödülleriyle birlikte S3 Sistem mesajının tek kez görünmesi.
- [ ] İzinli örneklemle baz çizgisi, pilot ve D1/D7 pencereleri tamamlandıktan sonra devam/düzelt/durdur kararı.

## Sunucu geçişi ve Android dağıtımı

Yerel provada 2.5.2 istemcisi 2.6.0 sunucusunda açıldı. Mevcut 2.5.2 sunucusu, desteklenen sürüm listesine 2.6.0 eklenmediği için 2.6.0 istemcisini açılışta `unsupported_client` ile durdurdu. Yayın günü önce 2.6.0 sunucusu açılır. Ardından sunucu sürümü, mevcut istemcinin oturum açması ve yeni Android adayının profil yüklemesi doğrulanır. Google Play dağıtımı bu kontrollerden sonra açılır.

Android dağıtımından sonra, S3 veri yazımı başlamadan önceki bir geri dönüş için 2.6.0 istemcisini açıkça kabul eden 2.5.2 sunucu kopyası incelenir. Bu kopyanın yayın öncesi denetiminde yedek ve veri uyumluluğu da doğrulanır. S3 başladıktan sonra geri dönüş hedefi, Devre Deneyi günlüğünü, makbuzlarını ve S3 ödül kayıtlarını okuyup koruyan bir 2.6 sürümü olmalıdır. [Geri dönüş denetimi](liveops-release-and-rollback.md)

## Fiziksel Android test paketi

**GRIDSHARD 2.6 TEST** uygulamasının kimliği `com.gridshard.review260`, görünür sürümü 2.6.0 ve sürüm kodu 19. APK `deliverables/2.6.0-S3-20261127/GRIDSHARD-2.6.0-19-TEST.apk` yolunda. Uygulama USB üzerinden PC’nin yerel test sunucusuna bağlanır ve yeni test hesabı Kor Fırlatıcı’nın açık olduğu hazır desteyle başlar.

Telefon bağlandığında önce `adb reverse tcp:8986 tcp:8986` çalıştırılır. Sunucu `python tools/run_s3_android_test.py qa_reports/s3-phone/source` ile başlatılır. Ödülsüz deste ve Günlük Devre Deneyi’nin fiziksel kabulü normal ayarla yapılır. `--dense` uzun performans provası için 30 etkin modül, 12 Kor Fırlatıcı ve artırılmış can kullanır. Fiziksel performans kabulünde hoparlör ve kulaklıkta atış/isabet ile savaş müziği, ayrıca en az beş dakika boyunca görüntü ve etkileşim takip edilir.

Test APK’nın imzası, sürüm numarası, USB adresi, 16 yön görseli ve dört ses dosyası denetlendi. 28 Kasım’da fiziksel telefonda USB bağlantısı ve uygulama açılışı doğrulandı. Günlük meta çarkındaki seçili alanın vurgusu 72 derecelik dilime hizalandı. Beş rengin iki sınırı da 320 ve 393 px genişlikte sınandı. Çekirdek diliminin tam aydınlandığı fiziksel telefon görüntüsü `qa_reports/s3-phone/physical-wheel-fixed-20261128.png` dosyasında. Kor Fırlatıcı’nın cihazdaki ses ve uzun maç kabulü açık.

Güncel test APK’sı fiziksel telefona kuruldu. Kalkan Açığı’nda Lazer geçici kalkanı 24’ten 19’a indirdi ve hedef CAN’ı 360 kaldı. Kalkan Kırıcı kalkanı sıfırladı, hedef CAN’ı 354’e indirdi ve atış dökümü gösterildi. Normal ödülsüz deste savaşında Kor Fırlatıcı ile rakip Darbe Topu’nun CAN’ı 198’den 182’ye düştü. Görsel deney ve atış dökümü üretim adayı AAB’den sonra eklendi.

Test APK SHA-256 `680e461a87e2d9957f418155822b9b0996ff9196eb3b0befc00ee29901442ed3`.

## Kalan işler

| İş | Zamanı veya koşulu |
| --- | --- |
| Fiziksel Android’de ses dengesi ve yoğun maç | Telefon oturumunda |
| Yayın iş akışındaki üretim konteyneri, Redis ve Caddy provası ile son TR/EN dar ekran turu | Yayın öncesi PC çalışması |
| 2.6.0 sunucu geçişi ve Android dağıtımı | 18 Ocak 2027 hedefi, sunucu önce |
| S2 ödül kapanışı ve S3 açılışı | 25 Ocak 2027 saat 03.00 TRT hedefi |
| Devre Deneyi pilot kararı | Onaylı gerçek örneklem ile ilk ve yedinci gün verileri toplandığında |

Kilitli 2.6.0 ürün kaynağına karşı yapılan sunucu provası, yalnız `qa_reports` altındaki aday kopyayı mühürler. [Takvim provası](../../tools/rehearse_s3_server_profile.py) · [Yayın planı](releases/2.6.0.md) · [Pilot karar ölçütleri](liveops-experiment-decisions.md)

İmzalı AAB SHA-256 `4edae36728f84784c490f213c1f2b7024507eb42b122ba803bf2cebedf466031`.
