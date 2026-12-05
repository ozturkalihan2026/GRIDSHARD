# GRIDSHARD — canlı operasyon ve ürün yönü

15 Kasım 2026 güncellemesi. 2.4.0/code15 yayımlandı; sıradaki paket 2.5.0'dır.
S1 ve iki turnuva 24 Kasım 03.00 TR otomatik açılır, 22 Aralık 03.00 TR kapanır.
Ardından düzenleme/dinlenme arası gelir; S2 ayrıca onaylanır ve kendiliğinden başlamaz.
Güncel kapsam, tarihler, uygulama ve dosya bağları [sürüm rehberindedir](GRIDSHARD_SURUM_UYGULAMA_REHBERI_20261104.md).
Bu belge önceki araştırmanın yerine güncel ürün ilkelerini ve üretilen takvim özetini tutar.

## Ürün ilkeleri

- Oyuncuya ilerleme, seçim, öğrenme ve ortak başarı için somut hedef sun.
- Mevcut savaşın okunabilirliği, bağlantı güvenilirliği ve oyuncu haklarını koru.
- S1 mevcut 24 modülle açılır; kaynak haftaları ve üç ana kozmetik tahsisi açık türlerdir.
- S2+ her sezonda gerçek hazır yeni modül ve özgün stok gerektirir.
- Dönem koleksiyonunu başka dönemde/mağazada tekrar satma veya dağıtma.
- Yeni oyun modlarını tek etkinlik penceresinde, ekonomi/katılım ölçümüyle başlat.
- Yeni para birimi, ücretli yeniden çekiliş, ticaret ve kalıcı ek PvP kuyruğu ilk kapsam değildir.
- Ortak sanat yönünü koru; yeni özellikler hak koruyan kapatma ve eski istemci kabulü alır.
- 2.6.0 ve sonraki her içerik paketine ilk kez oynanacak bir etkinlik ata. Pilot penceresini, ücretsiz katılımı, özgün ödül hakkını ve cihaz kabulünü sürüm planında birlikte göster. [Sürümlere göre etkinlik tasarımları](planning/event-formats-and-pilot.md)

### Her sürümde Sistem mesajları

- Her sürüm hazırlanırken güncelleme notu ve varsa sezon geçiş duyurusu, sabit kimlik, Türkçe ve İngilizce metin, sunucu yayın durumu ve UTC gönderim saatiyle planlanır. Oyuncuya takvim saati Türkiye saatiyle de yazılır. Uygulamanın kurulması gönderimi tetiklemez.
- Sürüm notu sunucuda o yayın için belirlenen tarihte açılır. Sezon duyurusu, takvim saati geldiğinde ve kapanış ödülleri kalıcı olarak Mesaj Kutusu’na kaydedildiğinde Sistem bölümünde açılır. Önceki sezonun bitişini, sıradaki sezonun başlangıcını ve doğrulanmış ödülleri açıklar. Ödül teslimi gecikirse duyuru bekler.
- Yayın kabulünde önceki desteklenen istemciyle ve yeni adayla erken görünmeme, geciken ödül, başarılı teslimden sonra tekil görünme ve sunucu yeniden başlatıldığında okunma durumunun korunması sınanır. Sezon duyuruları `server/data/season_transition_notices_v1.json` üzerinden yönetilir. [Sürüm hazırlık adımları](GRIDSHARD_SURUM_UYGULAMA_REHBERI_20261104.md#her-sürümde-duyuru-kabulü)

## Bağlı belgeler

- [Ayrıntılı uygulama planları](GRIDSHARD_SURUM_UYGULAMA_REHBERI_20261104.md).
- [Checklist](GRIDSHARD_GELISIM_CHECKLIST_20261103.md) ve [backlog](planning/gridshard_development_backlog_v1.json).
- [Teknik sözleşmeler](GRIDSHARD_GELISIM_PROJESI_TEKNIK_TASARIM_20261103.md).
- [Etkinlik araştırması, Rastgele Deste pilotu ve sonraki etkinlik briefleri](planning/event-formats-and-pilot.md).
- [Ödül araştırması](GRIDSHARD_MAGAZA_ODUL_ARASTIRMASI_20261103.md) ve [portföy](GRIDSHARD_ODUL_PORTFOYU_VE_SURUM_TAKVIMI_20261103.md).

## Sürüm takvimi

Bu bölüm takvim JSON'undan üretilir; hedef tarihler otomatik yayın kararı değildir.

<!-- release-calendar:begin -->
**Güncel sezon ve ara kararı:** S1 sonrası 13 gün, S2–S5 kapanışları sonrası 7 gün, S6 sonrası 14 gün sezon arası. S6 21 Haziran 2027’de kapanır. S7, S6 ödül teslimi doğrulanıp S7 içeriği onaylandığında 5 Temmuz 2027’de açılır. Kapanış ödülleri hesaba işlendiğinde sunucu sıradaki sezonun Sistem mesajını gösterir. Tüm sınırlar Türkiye saatiyle 03.00.

**2.4.0 geliştirme ve yayın kararı:** 6 Kasım 2026 kararı: 2.4.0 yayınlanana kadar açık geliştirme sürümüdür. Hata düzeltmeleri, UI iyileştirmeleri ve kabul edilen eklemeler aynı 2.4.0 adayında birikir; her düzeltmede 2.4.1 açılmaz. Test paketleri gerektiğinde yeniden üretilir; mağaza yüklemesi gerektirirse Android versionCode ilerler, görünen sürüm 2.4.0 kalır. Sunucu geçişi ve son kaynaktan üretilecek imzalı AAB dağıtımı planlanan yayın zamanında, kabul kapıları tamamlanınca yapılır. Hazır test APK’sı yayımlanmış sürüm veya dağıtıma hazır son AAB kabul edilmez. Genel sürüm ve sezon takvimi korunur; yeni fikirler uygun sürümün backlog, kapsam ve kabul maddelerine eklenebilir, tarih değişikliği ayrıca planlanır. 2.4.0 yayımlandıktan sonraki ayrı hata düzeltme yayını 2.4.1 olur; sonraki minor/major yayınlarda mevcut sürümleme kuralı sürer. 13 Kasım 2026 ek kararı: zorunlu yama nedeniyle yalnız 2.4.0 geçiş hedefi 23 Kasım yerine 13 Kasım 22.00–14 Kasım 00.00 TR olarak öne alındı. Kapsam kapanışı ve son kabul aynı gün yapılır; açık cihaz/CI/yedek/restore kapıları geçmiş sayılmaz. Sunucu geçişi ve imzalı AAB hazırlığı ev bilgisayarında; mağaza inceleme/dağıtım sonucu ayrıca doğrulanır. S1–S6, haftalık ve koşullu takım turnuvası takvimi değişmedi. 13 Kasım evde son karar: geçiş şimdi yapılır. S1, haftalık ve takım turnuvaları 24 Kasım 03.00 TR aynı anda başlar; 22 Aralık 03.00 TR biter. Günlük giriş ve sezon ödülleri sezon kapısına bağlıdır; ücretli sezon sütunu mağaza gibi gizlidir. 15 Kasım kararı önceki 30 Kasım hedefini değiştirir: S1 ve iki turnuva 24 Kasım 03.00 TR otomatik açılır; dört tam hafta sonunda 22 Aralık 03.00 TR kapanır. Oyuncu girişi olmadan kalıcı kapanış/ödül teslimi çalışır. Sonrasında sezon arası vardır; S2 için ayrı operatör kararı gerekir.

**2.5.0 geliştirme ve yayın kararı:** 26 Kasım 2026 kararı. S2, mevcut tasarım ve 21 Aralık Android yayın hedefi korunarak 2.5.2 paketiyle gelir. S1, 22 Aralık saat 03.00 TRT’de kapanır ve ödüller kalıcı olarak kayda geçer. S2 ve iki turnuva 4 Ocak 2027 saat 03.00 TRT’de bu kayıt ve gözden geçirilmiş S2 kataloğuyla otomatik açılır. Geri Tepme Topu 600 kupa eşiğinde bedelsiz ve kalıcı olarak açılır. Yedi ödül kaynağı, Mühendis Kasası, üç mağaza teklifi ve yeni menü ile savaş müzikleri S2 açılışını bekler. Mağaza yalnız oyun içi para kullanır. İmzalı Android paketinde reklam ve ödeme bileşenleri bulunmaz. İnsanlı denge testi kapsamdan çıkarıldı. S1 kapanış ve teslim tutanakları ile S2 canlı açılışı yayın takibinde.

**2.6.0 geliştirme ve yayın kararı:** 28 Kasım kararı. Kalkan Açığı ve tek hamlelik deney vitrini 2.6.0 kapsamından çıkarıldı. LIVE-02 ve LIVE-03, 8–15 Şubat S3 ilk haftasında gerçek savaşla Rastgele Deste pilotunu ve günlük ilk galibiyet ödülünü hazırlar. LIVE-12 ve ANALYT-02 sonraki etkinlik brieflerini ve pilot ölçümünü izler. Kor Fırlatıcı, S3 kozmetikleri ve ödülsüz deste denemesi sürüm kapsamındadır. Android yayın hedefi 18 Ocak, S3 hedefi 8 Şubat 2027.

| Sürüm | Çalışma dönemi | Kapsam kapanışı | Hedef yayın | Sezon başlangıcı | Oyuncuya gelen ana içerik | Kesinlik |
| --- | --- | --- | --- | --- | --- | --- |
| **[2.4.0](planning/releases/2.4.0.md)** | 04.11.2026–13.11.2026 | 13.11.2026 | **13.11.2026** | 24.11.2026, 03.00 TR (otomatik açılış) | Mevcut 24 modülle ilk sezon; mevcut kozmetiklerin tekil tahsisi, kaynak ödüllü haftalar, güvenli kapanış ve sürüm geçişi. Bütün geri/ileri gezinme düğmelerinde ortak son sarı tasarım; saldırı VFX ve çekirdek seslerinde eksik bağlantı/cızırtı düzeltmesi. Sabit ödül kasalarında çekirdek teslimi ve Topla açılış animasyonu; mevcut XP eşiğini koruyan günlük/sezonluk Devre Emirleri. AAB değiştirmeden 2.3.0 Sistem mesajında 13 Kasım 22.00–14 Kasım 00.00 TR bakım ön duyurusu; 2.4.0 sunucu/AAB sonrasında ayrı kimlikli turnuva penceresi. S1 ve ilk haftalık turnuva 24 Kasım 03.00 TR. Arkadaşlar sayfasındaki Gelen/Giden İstek yazılarının üstüne taşan çizgi düzeltilir. İlk sezonda 240 bot, 12 takım, gerçek sıra ve kalıcı ödül ertelemesi; turnuvalarda ÖDÜLLER sekmesi; bütün arkadaş sekmelerinde çizgisiz tasarım. Zorunlu yama için erken geçiş duyurusu ayrı kimlikle yeniden gönderilir. Gerçek para satın alma girişleri ve savaş sonu reklamı kod silinmeden istemcide gizlenir; mevcut haklar ve oyun içi para sandıkları korunur. | yayımlandı |
| **[2.5.0](planning/releases/2.5.0.md)** | 24.11.2026–14.12.2026 | 14.12.2026 | **21.12.2026** planlanan hazırlık; erken geçiş kararlılık kabulüne bağlı | 04.01.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Mühendis seçim kasası ve tek garantili parça teklifi; Geri Tepme Topu; ikinci sezon için 6 yeni oyuncu kozmetiği ve mağazaya ayrı 4 öğe. En az bir yeni menü ve bir özgün savaş bestesi; merak/umut ve kontrollü rekabet. Tamamen ücretsiz/reklamsız ilerleme için Akı ve Devre Kredisi kaynak-harcama dengesi; mevcut günlük/sezonluk emir, giriş, ücretsiz sezon yolu ve maç sonucunun para dengesi ve sezon arası erişim. | hedef |
| **[2.6.0](planning/releases/2.6.0.md)** | 22.12.2026–11.01.2027 | 11.01.2027 | **18.01.2027** | 08.02.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Rastgele Deste pilotu ve günlük ilk galibiyet ödülü, ödülsüz deste denemesi, Kor Fırlatıcı ve üçüncü sezon için 6 yeni oyuncu kozmetiği. | tahmin |
| **[2.7.0](planning/releases/2.7.0.md)** | 19.01.2027–08.02.2027 | 08.02.2027 | **15.02.2027** | 15.03.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Üç duraklı Devre Seferi PvE etkinliği, ara kayıt ve bir bonus yan rota; dördüncü sezon için 6 yeni oyuncu kozmetiği; Darbe Muhafızı hedefi. En az bir yeni menü ve iki özgün sefer savaş bestesi; gizem, keşif gerilimi ve cesaret. Koleksiyon kimliğiyle rock/elektro çeşitliliği; sonraki hip-hop/pop setleri için özgün eskiz ve ayrı kapasite kabulü. | tahmin |
| **[2.8.0](planning/releases/2.8.0.md)** | 16.02.2027–08.03.2027 | 08.03.2027 | **15.03.2027** | 19.04.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Akım Fırtınası etkinliği. Takım ortak hedefi ve kişisel ikmal hakkı; ilk küçük ustalık hattı; beşinci sezon için yeni ödül setleri ve Toparlanma Feneri hedefi. | tahmin |
| **[2.9.0](planning/releases/2.9.0.md)** | 16.03.2027–05.04.2027 | 05.04.2027 | **12.04.2027** | 24.05.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Ayna Devre etkinliği, Eşik Siperi ve altıncı sezon ödül setleri. Aktif rakip verisi uygunsa eşit seviyeli Draft için sınırlı pilot hazırlığı. | koşullu |

| Sezon | Başlangıç — bitiş (bitiş hariç) | Modül planı |
| --- | --- | --- |
| S1 | 24.11.2026–22.12.2026, 03.00 TR (otomatik açılış) | Mevcut 24 modül; yalnız ilk sezon istisnası |
| S2 | 04.01.2027–01.02.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Geri Tepme Topu |
| S3 | 08.02.2027–08.03.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Kor Fırlatıcı |
| S4 | 15.03.2027–12.04.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Darbe Muhafızı — ayrıntılı üretim eforu 4 Ocak kontrolünde yeniden tahmin edilecek |
| S5 | 19.04.2027–17.05.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Toparlanma Feneri — ayrıntılı üretim eforu 4 Ocak kontrolünde yeniden tahmin edilecek |
| S6 | 24.05.2027–21.06.2027, 03.00 TR (önceki sezonun ödül dağıtımı tamamlandıktan sonra otomatik açılış) | Eşik Siperi, Arena 10’da 3.650 zirve kupasında ücretsiz ve kalıcı açılır |

### Paket başına yeni etkinlik

Her içerik sürümü sunucu takvimiyle açılan bir yeni etkinlik planlar. Aşağıdaki tarihler pilot hedefidir. Açılış ve kapanış saatleri 03.00 Türkiye saati. Kapanışta yeni giriş sona erer.

| Sürüm | Yeni etkinlik | Planlanan pilot penceresi | Ödül hedefi |
| --- | --- | --- | --- |
| 2.6.0 | Rastgele Deste | 08.02.2027–15.02.2027 | Günün ilk galibiyeti 20 Devre Kredisi ve 2 Akı kazandırır |
| 2.7.0 | Devre Seferi | 15.03.2027–22.03.2027 | İlk final zaferinden sonra hedefli modül parçası seçilir |
| 2.8.0 | Akım Fırtınası | 19.04.2027–26.04.2027 | İlk galibiyetten sonra Devre Kredisi veya Akı seçilir |
| 2.9.0 | Ayna Devre | 24.05.2027–31.05.2027 | İlk galibiyette seçilen role bağlı modül parçaları verilir |

**2.4.0 sunucu bakım penceresi:** 13.11.2026 22.00 → 14.11.2026 00.00, Türkiye saati; yaklaşık 2 saat. Sezon açılışı ayrı tarihtedir.

**Canlı sunucu geçişi:** Uzun savaş kararlılığı doğrulandıktan sonra S1 sürerken yapılabilir. En erken 24.11.2026 03.00 TR. Kesin bakım penceresi bekliyor.

<!-- release-calendar:end -->
