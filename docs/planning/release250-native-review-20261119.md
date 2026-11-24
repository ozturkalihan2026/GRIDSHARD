# 19 Kasım · 2.5.0 ayrı Android incelemesi

Telefon oturumu kullanıcının “Telefonu çıkaracağım artık / çıkmam lazım”
isteğiyle kapatıldı. Sonraki “sen kodlama ve düzenlemelerine devam et”
talimatı bilgisayardaki çalışmayı sürdürür. Yeni cihaz işlemi yapılmaz.

## Tamamlanan kontroller

- `com.gridshard.review250`, “GRIDSHARD 2.5 TEST” ayrı debug APK'sı üretildi.
  Açılış, ayarlar, Android ve yalnız localhost inceleme API'si2.5.0 ile eşleşti.
  Ana kaynak2.4.0/code15, canlı oyun, eski test uygulaması ve S1 aynı kaldı.
  Testteki code15 ayrı uygulamaya aittir; Play için yeni numara ayrılmadı.
- Gerçek APK'de8596 tanımlı DEX sınıfı, beklenen dört Capacitor eklentisi ve
  aapt ile çözümlenen birleştirilmiş manifest incelendi. AdMob/Native Purchases,
  Billing/reklam sınıfları ve izinleri yok. Native mağaza köprüsünün kaynak
  dosyası korunuyor, uygulaması bundle'a alınmıyor. Bu debug incelemesi son
  imzalı AAB/R8/Console kabulünü tamamlamaz.
- Kullanıcının bildirdiği koleksiyon hatası düzeltildi: `unifiedModuleTile`
  görsele yalnız ad geçiriyordu. Kart kalıcı kimliğini taşıyor; eski adla
  çağıran ödül/diğer yüzeyler de yalnız onaylı katalogdan eşleniyor. Bilinmeyen
  açık kimlik başka kartın görselini alamıyor. Telefonda küçük kartın gerçek
  `recoil_cannon-ne.webp` görseli512px olarak yüklendi.
- Gerçek paketli Android WebView, yüksek grafik/perspektif:15.256ms örnek,
 906 kare,59,4FPS, p95=16,5ms, jank oranı0,0011, donma0; değişmeyen bütçe PASS.
  Test API'si pakette bulunmuyor. Yeni savaş katmanları çözümlendi ve dört
  Geri Tepme Topu sesinin gerçek playback sonucu true oldu.
- Menü5/savaş50/efekt100 seviyeleriyle kullanıcı hoparlörde menü için
  “Duyuluyor, dengeli”, savaş için “Müzik ve efektler dengeli”, kulaklıkta
  “Kulaklıkla da dengeli” yanıtlarını verdi. Menüde ilk yeni parça inceleme
  için seçildi; ses yöneticisi, kazançlar ve miks değiştirilmedi.

APK SHA-256: `2c3c532dec0bb16f225ee0275c2b045cea7eefe094a9d66b8030edd2274d434d`.
Makine kaydı: `release250-native-review-20261119.json`. Başka build'e bu hash
veya insan onayı aktarılmaz. Otomatik iki oyunculu kanıt ayrı
`recoil-cannon-pvp-250-v1.json` dosyasındadır; insan PvP değerlendirmesi değildir.

## Telefon kapandıktan sonraki kod

Yerel cihaz denetleyicisi Home sonrası `document.hidden` bekledi; bu varsayım
doğrulanamadı. Sonraki kod mevcut blur/focus/visibility davranışının yanına
Capacitor App `appStateChange` ve ilk `getState` bilgisini bağlar. Native
inactive bilgisi varken geç DOM odağı müziği açamaz. Eski async snapshot yeni
olayı geçersiz kılamaz; geç dinleyici kaydı unbind sonrası kaldırılır. Köprü
olmadığında web/DOM davranışı sürer. İlgili9 test PASS.

Müzik dosyaları, miks ve kullanıcı seviyeleri aynıdır. Ses içeriği onayı
yukarıdaki incelenmiş APK kapsamındadır; yeni yaşam döngüsü bağlantısının
fiziksel arka plan/geri dönüş/yeniden açılış kabulü sonraki telefon oturumuna
bırakıldı. `native_lifecycle_accepted=false` korunur.

macOS WebKit, insan karşı oyun, son imzalı AAB, Console ve gelecekte S1 ödül
kapanışı açık yayın koşullarıdır. Bu inceleme gerçek sahiplik/takvim yayını
yapmadı; aday yalnız ayrı test kopyasında açıldı.
