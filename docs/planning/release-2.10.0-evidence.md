# 2.10.0 · Sezon 7 kabul provası

7 Aralık 2026. Takvim adayı yayımlanan 2.9.0 kaynak kopyası üzerine hazırlandı. Sezon 1–6 tarihleri ve önceki ödül tahsisleri korundu. Sezon 7 üç etkinlik ile yedi ödül kaynağına bağlandı. Takvim adayı ve sonuçlar `qa_reports/2.10.0/s7-calendar-candidate/` altında. İlk prototipin fiziksel Android kabulü 8 Aralık’ta tamamlandı. Güncel rotaların fiziksel cihaz provası açık.

`tools/prepare_s7_candidate.py` sezon takvimi ve ödül stoğunu 2.10.0 kaynak adayına bağlar. Sunucu ve istemci sürüm kimliği, 24 numaralı yerel Android aday sürümü, iki dilli sürüm notları ve 2.9.0 istemci uyumu kaynak denetiminden geçti. Ayrı kaynak dizininden web derlendi ve üretim açılış mantığı Sezon 2–7 verileriyle yerelde sınandı.

## Takvim sınırları

Tüm saatler Türkiye saatiyle 03.00. Açılış anı pencereye dâhil, kapanış anında yeni katılım kesilir.

| 2027 dönemi | Açılış | Kapanış |
|---|---|---|
| Sezon 6 sonrası dinlenme | 21 Haziran | 5 Temmuz |
| Sezon 7 | 5 Temmuz | 2 Ağustos |
| Akım Fırtınası | 5 Temmuz | 12 Temmuz |
| Kırılma Noktası | 12 Temmuz | 19 Temmuz |
| Takım İkmali | 23 Temmuz | 26 Temmuz |

Takvim provası 57 saat noktası kullandı. Sezon 6 kapanış kaydı bulunmadığında Sezon 7 kapalı kaldı. Kayıt işlendiğinde sezon ve takım turnuvası 14 günlük aradan sonra açıldı. 2.9.0 sunucu sürümünde ve Kırılma Noktası takvim yuvası planlı durumdayken sezon kapalı kaldı. 2.10.0 adayında etkinlikler belirtilen aralıklarda açıldı. Turnuvalar hariç en fazla bir etkinlik eşzamanlı açık kaldı. Kapanış işçisinin ödül teslimi ve tekrar çağrıda aynı kapanışın ikinci kez işlenmemesi ayrı sunucu testlerinde doğrulandı.

## 11 Aralık 2026 kapanış provası

Dondurulmuş rota adayında günlük görev tarihi boş olan eski bir hesabın sezon kapanışını durdurduğu yeniden üretildi. Düzeltilmiş `qa_reports/2.10.0/source-2.10.0-closeout` adayı, geçerli tarihi olmayan günlük görevi atladı ve kazanılmış sezon ödüllerini teslim etti. 2 Ağustos 2027 saat 03.00 TRT’deki kapanışta Sezon 8’in 9 Ağustos saat 03.00 TRT açılışı gösterildi. Sezon 8, 2.10.0 adayında kapalı kaldı.

İzole oyuncu kaydıyla kapanış tekrar çalıştırıldığında arşiv ve ödeme kayıtları değişmedi. Sezon Yolu, sezon liderliği, takım turnuvası ve dört haftalık turnuvanın ödülleri açıldı. Aynı kasa isteği bakiyeyi ikinci kez artırmadı. Geçiş duyurusu Türkçe ve İngilizce doğrulandı. Aynı oyuncunun Sezon 7 arşivi, teslim kaydı ve kozmetiği 2.11.0 ile açılan Sezon 8’e taşındı. Sonuç `qa_reports/2.10.0/rollover-20261211.json` dosyasında.

Düzeltilmiş 2.10.0 (24) APK ve AAB, yükleme sertifikası ve 801 web dosyasıyla doğrulandı. Paket raporu `qa_reports/2.10.0/android-package-audit.json` dosyasında. Kalkan Hattı, Topçu Hattı ve Takım İkmali hafta sonu hedefinin fiziksel cihaz kabulü açık.

15 Aralık 2026’da 2.10.0 (24) güncel rota test APK’sı fiziksel Android telefona kuruldu. Kırılma Noktası savaşı rota seçimine ulaştı. İzole oyuncu kaydında ilk galibiyet için tek teslim ve 10 Lazer parçası görüldü. USB bağlantısı kesildiği için iki rotanın tam cihaz provası ve Takım İkmali’nin Arena, katkı ve ödül akışı açık kaldı.

## Süre ödülleri fiziksel Android provası

15 Aralık 2026’da süre ödüllerini içeren 2.10.0 (24) yerel APK’sı üretildi ve telefona kuruldu. Kalkan Hattı 58,8 saniyede Gümüş olarak tamamlandı ve 18 Lazer parçası verdi. Aynı hesap Topçu Hattı’nı 43,5 saniyede Altın olarak tamamlayıp 7 Lazer parçası daha aldı. Yerel oyuncu kaydı iki ödülün toplamını 25 parça olarak doğruladı. Telefon etkinlik ekranında bırakıldı.

## Takım İkmali fiziksel Android provası

15 Aralık 2026’da güncel 2.10.0 (24) test APK’sıyla Arena’ya girildi. İki maçta da rakip modül yerleştirdi. Test düzeni iki maçı çekirdek yıkımıyla bitirdi ve kişisel katkı 2/2 oldu. Diğer iki üyenin katkıları test düzeninde tamamlandı. Takım hedefi 8/8 olduktan sonra etkinlik penceresi kapatıldı. Oyuncu takım sayfasından 30 Devre Kredisi ve 2 Akı aldı. Tekrarlanan talep aynı makbuzu döndürdü. Rapor `qa_reports/2.10.0/supply-physical-final-20261215/result.json` dosyasında.

## Kırılma Noktası rota dengesi

10 Aralık 2026’da Kalkan Hattı ve Topçu Hattı tasarımı denendi. İki iç hatta da aynı savaş anında ve aynı Akım ile girilir. 384 simülasyonda yedi saldırı düzeni ve bir pasif kontrol, 24’er yerleşim tohumu ile iki rotada çalıştırıldı. Kalkan Kırıcı ağırlıklı düzen Kalkan Hattı’nda 76,5 sn, Topçu Hattı’nda 89,5 sn medyan verdi. Lazer, Sönümleyici, Darbe Topu ve Onarım kullanan düzen sırasıyla 56,1 ve 51,1 sn medyan verdi. İlk düzende Kalkan Hattı medyan olarak iki daha az kayıp verdi. İkinci düzen iki hattı da modül kaybetmeden bitirdi. Ham sonuçlar `qa_reports/2.10.0/breakpoint-route-balance.json` dosyasında.

## İlk prototipin denge sonuçları

Aynı yerleşim tohumlarıyla 288 savaş çalıştırıldı. Beş saldırı düzeni ve bir pasif kontrol 24 tohumda, iki rotada denendi. Beş saldırı düzeni iki rotada da tüm maçları kazandı. Modül yerleştirmeden yapılan 48 kontrol maçı mağlubiyetle bitti. Saldırı düzenlerinde 6 saniye beklemek iç hat açılırken iki ek Akım sağladı ve rakibe ek Bariyer kurdu. Erken geçiş tüm düzenlerde daha kısa sürdü. Kazanılan maçlarda oyuncu çekirdeği tam CAN ile bitti. Sezon 7 pilotu için savaş değerleri korundu.

| Modül oynatma düzeni | Erken geçiş medyanı | Bekleme medyanı |
|---|---:|---:|
| Lazer | 38,1 sn | 51,1 sn |
| Darbe Topu | 39,2 sn | 52,7 sn |
| Füze Fırlatıcı | 58,8 sn | 70,8 sn |
| Altı kartlı karma | 43,8 sn | 55,8 sn |
| 8 saniye aralıklı karma | 50,1 sn | 66,2 sn |

Ham denge sonuçları `qa_reports/s7-breakpoint-balance.json` dosyasında. 320 piksel mobil tarayıcı provasında iki rotanın savaş arayüzü, bekleme sayacı, ek Bariyer ve ilk galibiyet ödülünün simgesi görüldü. Aynı hesabın ikinci galibiyetinde ödül tekrarlanmadı.

## İlk prototipin fiziksel Android kabulü

8 Aralık 2026’da 2.10.0 (24) aday kaynağından yeni yerel test APK’sı hazırlandı. Paket denetimi 803 web dosyasını, `com.gridshard.localdebug` kimliğini, güvenli depo köprüsünü ve dağıtım ayarlarını doğruladı. APK Android 16 telefona kuruldu ve yerel 2.10.0 test sunucusuna bağlandı. Google Play kurulumu 2.9.0 (23) olarak kaldı.

Fiziksel testte dokunmatik girişle erken geçiş ve altı saniye bekleme rotaları kazanıldı. Ek Bariyer yalnız bekleme rotasında oluştu. İlk galibiyette 10 modül parçası ve simgesi göründü. İkinci galibiyet aynı ödülü tekrarlamadı. Uygulama yeniden açıldığında ödül durumu korundu ve yerel sunucuda tek teslim kaydı bulundu. Rapor ve ekran görüntüsü `qa_reports/2.10.0/breakpoint-physical-android/` altında.

Pixel 10 emülatörüne kurulan test APK’sı yerel 2.10.0 aday sunucusuna bağlandı. Android WebView’de dış hat ve iki geçiş rotası tamamlandı. İlk galibiyette modül parçası ve simgesi göründü. İkinci galibiyet aynı ödülü tekrar vermedi. Test raporu `qa_reports/2.10.0/breakpoint-native-android/` altında.
