# RELEASE-02 · 2.5.0 yayın hazırlığı

## 26 Kasım · 2.5.2 ve otomatik S2 geçişi

- [x] Canlı sunucu 2.5.2’ye geçti. PostgreSQL ve çalışma verisi yedeklendi. S1 ile takım turnuvası aktif ve canlı modül kataloğu 24 kart.
- [x] 2.5.2 (18) imzalı AAB Play Console Üretim taslağında, Türkçe ve İngilizce sürüm notları kayıtlı. Paket portre yönünde ve reklam/ödeme bileşenleri paketten çıkarılmış. Play, yerel hata ayıklama sembolleri için engelleyici olmayan bir öneri gösterdi.
- [x] Yayın imajıyla S1 kapanış koşulu, S2 açılış/bitiş saniyeleri, dört turnuva haftası, 600 kupa eşiği ve yedi ödül kaynağı doğrulandı. İki derlemenin mağaza görselleri ve kaynak hash’leri eşleşti.
- [ ] 21 Aralık hedefi doğrultusunda Play incelemesi ve kullanıcı dağıtımı.
- [ ] 22 Aralık 03.00 TRT’de canlı S1 kapanışını, oyuncu ödül makbuzlarını ve bot ödülü ertelemelerini kontrol et.
- [ ] 28 Aralık 03.00 TRT’de canlı S2 ve iki turnuvanın açılışını, ilk oyuncu koleksiyonunu ve ödül önizlemesini kontrol et.

## 25 Kasım · Yayın ve sezon denetimleri

2.5.0 geliştirme listesi kapandı. Kullanıcı mevcut imzalı 2.5.1 (17)
paketini 2.5 serisinin son Android paketi olarak kabul etti. İnsanlı denge
testi kapsamdan çıkarıldı. Reklam ve Veri Güvenliği beyanları tamamlandı.
Son Play Console kontrolünde paket ve reklam beyanı incelemedeydi.

- [ ] 2.5.1 ve reklam beyanı yayımlandığında mağaza metni, reklam etiketi,
  günlük ödül, ücretsiz mağaza ve Play Games girişini kontrol et.
- [ ] 22 Aralık saat 03.00 TRT S1 kapanışını, ödül makbuzlarını, botlara
  denk gelen ödüllerin ertelemesini ve sahiplikleri kontrol et.
- [ ] 28 Aralık saat 03.00 TRT hedefi için S2 canlı kurulumunu ve açılış
  koşullarını doğrula. Yedi ödül kaynağı hazır. Geri Tepme Topu mevcut
  Android paketinde bulunmadığı için canlı katalog ve istemci uyumu ayrıca
  doğrulanmalı.

## 19 Kasım · Hazırlık kaydı

19 Kasım 2026 · dağıtım izni veya yayın kabulü değildir. Kaynak sürümü
2.4.0/code15, çalışma dalı `codex/develop-2.5.0` kalır. AAB üretilmedi,
canlıya geçilmedi. Tek görev kaynağı gelişim backlog'u; uygulama özeti
`release-250-execution.md` dosyasındadır.

## Vazgeçilmez paket koşulu: reklam ve gerçek para yok

2.5.0 ve sonrası paketlerde AdMob, Native Purchases, native mağaza köprüsü,
BILLING, reklam ve AdServices izinleri bulunmayacak. Yalnız düğmeleri
gizlemek yeterli değildir. Kanonik kaynaklar, lockfile, işlem/iade kayıtları
ve kazanılmış haklar korunur. Yeni teklifler yalnız oyun parası kullanır.
`mobile-250-without-monetization.md` ve `new-products-store-review.md`
bu koşulun kaynak, son AAB, cihaz ve Console kabulünü ayrı ayrı kaydeder.

## Hazırlanmış yazılım ve kanıt

| Alan | Kanıt / sınır |
| --- | --- |
| Seçim ve mağaza | `reward-choices-250-acceptance.md`, `shop-transactions-250-acceptance.md`, `shop-ui-250-acceptance.md`; gerçek API, tekrar/atomiklik/eski hak senaryoları. |
| Ücretsiz ilerleme | `free-economy-250-acceptance.md`, `recoil-cannon-free-acquisition-acceptance.md`; beş kanal, sezon arası, yeni modülün ücretsiz edinimi. |
| Sanat ve vitrin | `art-2.5.0-acceptance.md`, `collection-showcase-250-acceptance.md`; altı sezon ve ayrı dört mağaza öğesi; taslak sahiplik vermez. |
| Müzik | `release250-music-acceptance.md`. Özgün menü ve savaş besteleri, Android hoparlör/kulaklık, yaşam döngüsü ve imzalı AAB'lerde ses dosyası doğrulaması tamamlandı. |
| Denge | `module-balance-250-acceptance.md`. Kontrollü motor ve iki oturumlu PC kanıtı kaydedildi. |
| Kalıcılık / kapatma | `reward-persistence-migration.md`, `liveops-release-and-rollback.md`; yeni edinim durdurulurken kazanılmış hak korunur; otomatik restore yok. |
| Analitik | `liveops-analytics-schema.md`; yetişkin isteğe bağlı onay, silme, küçük gruplar ve gözlem kaybı sınırı. |
| Ortak arayüz | `ui-acceptance-matrix.md`; dil/mobil/odak/kare bütçesi, gerçek cihazdan ayrılan yerel matris. |

## Yayın günü sıralı kontrol

- [x] CARD-01 kartı, Android test paketi ve yerel iki oturumlu maçlarla doğrulandı. Kullanıcı kart kabulünü kapattı.
- [x] BALANCE-01 kontrollü motor ve iki oturumlu PC maçlarıyla kapatıldı.
- [x] AUDIO-03 güncel Android test APK’sında arka plan, geri dönüş ve yeniden açılış kontrolü.
- [x] AUDIO-03 menü bestesi ve yedi savaş katmanının codec dosyaları imzalı 2.5.0 ve 2.5.1 AAB'lerde doğrulandı.
- [ ] Bütün RELEASE-02 bağımlılıkları kabul edildi; nihai kaynakta yerel kalite komutları ve mümkünse CI geçti.
- [ ] S1 22 Aralık kapanışı, ödül makbuzları, ertelenen bot ödülleri ve sahiplik uzlaştırması doğrulandı. 21 Aralık paket hazırlığı tek başına canlı geçiş değildir.
- [ ] Son sürüm kimliği istemci/sunucu/Android/açılış/ayarlar/uyumluluk listesinde birlikte2.5.0; versionCode mevcut Play kayıtlarıyla doğrulandı. Bugün yeni kod numarası ayrılmadı.
- [ ] İki dilli sürüm notu/ön duyuru kabul edilip ilgili kataloglara eklendi; eski okunma kimlikleri korunur. Aşağıdaki taslak erken yayımlanmaz.
- [ ] Temiz commit/tag ve `config/release-candidates/2.5.0.json` tam commit'e sabitlendi. Mevcut `tools/release_candidate.py` ile izole kaynak hazırlanır; yeni, paralel paketleme yolu yok.
- [ ] İzole adayda `python tools/release_candidate.py 2.5.0 aab`; imzalı çıktıda `audit_android_r8.py` ve gerçek cihaz kabulü PASS. SDK/izin yokluğu bu son dosyada doğrulandı.
- [ ] Aynı adaydan sunucu paketi; yedek/geri dönüş sözleşmesi, health ve eski-yeni istemci uyumu doğrulandı. Uyumsuz eski build'e dönüş yerine yeni edinimleri durdurup düzeltme yapılır.
- [ ] Console reklam/ürün/Veri Güvenliği beyanları gerçek paketle eşleşti; sonra kontrollü dağıtım ve kullanıcıya açık rozetler doğrulandı.

S2'nin açılışı onaylı ekonomi, modül, takvim ve ödül kaynaklarının canlıda
doğrulanmasına bağlıdır. 25 Kasım sonrasında bu adımlar yukarıdaki yayın ve
sezon denetimleri listesinde izlenir.

## Oyuncu mesajı taslağı — erken yayın yok

TR: Mühendis Kasasıyla ödülünüzü seçin; oyun parasıyla edinilen yeni
teklifleri ve koleksiyonları keşfedin. Profil ve takım vitrini, yeni menü
ve savaş müzikleri geliştirildi. Reklam ve gerçek para ödeme bileşenleri
bu paketten çıkarıldı; mevcut ilerlemeniz ve kazanılmış haklarınız korunur.
Yeni sezon içerikleri kendi başlangıç tarihinde ve kabulünden sonra açılır.

EN: Choose your reward in the Engineer Case and discover new offers and
collections earned with in-game currency. Profile and team showcases and
menu and battle music have been improved. Advertising and real-money
payment components have been excluded from this package. Your progress
and earned entitlements are preserved. New season content opens on its
approved start date after acceptance.

Yeni modül ve ekonomik miktarlar son denge/kabulden sonra somutlaştırılır;
bugün taslak mesaj yayımlanan özellik veya nihai sürüm notu sayılmaz.

## 19 Kasım inceleme ilerlemesi

Kartın küçük görseli düzeltildi ve ayrı Android test uygulamasında doğrulandı.
Reklam/ödeme dışlaması gerçek debug APK'de, yeni müzikler hoparlör/kulaklıkta
ve savaş kare bütçesi gerçek WebView'de kabul edildi. Ayrı inceleme dosyaları
`release250-native-review-20261119.md/json`; resmî aday, imzalı AAB, mağaza veya
sezon açılışı değildir. Eski inceleme kopyası/APK değişmez; sonraki test için
`prepare_mobile_review.py` yeni bir kopya üretir. Sonradan kodlanan native
App yaşam döngüsünün 20 Kasım Android kontrolü geçti.
