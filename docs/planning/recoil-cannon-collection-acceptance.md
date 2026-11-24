# Geri Tepme Topu — TR/EN kart, yetenek ve kilit ekranı

18 Kasım 2026. CARD-01'in koleksiyon ekranı kademesi; yeni kartın yayın
onayı değildir. Oynanabilir kaynak katalog 24 modül, başlangıç destesi 6
modül ve adayın durumu `planned` kalır.

## Teslim

- Gerçek sunucu kataloğunda adayın Türkçe/İngilizce açıklama, imza,
  görünür atış ve karşı oyun metinleri hazır. Metin kaydı kartı kataloğa
  eklemez; yalnız kart onaylı runtime'a alındığında kullanılır. Önceki
  tarayıcı fixture'ının İngilizce açıklama eklemesi kaldırıldı; test gerçek
  katalog metnini kullanır.
- Genel sekmesinde güçlü tek atış, kendi CAN aşınması ve 1 CAN alt sınırı
  birlikte açıklanır. EMP/kalkan/zırh/Faz karşı oyunu ayrı okunur.
- Kilit koşulu **Arena3 /600 zirve kupa** olarak gösterilir. Kartın
  1. seviyede ücretsiz ve kalıcı açıldığı; kupa kaybında veya sezon sonunda
  yeniden kilitlenmeyeceği belirtilir. Parça ve Devre Kredisi yükseltme
  içindir. Ücretsiz metin yalnız sunucunun kalıcı/seviye1/sıfır kredi/
  sıfır Akı edinim sözleşmesi varsa gösterilir.
- İstatistik sekmesi aynı yetenekli seviye hesabını kullanır. Atış başına
  kendi CAN bedeli ayrı değerdir. Sonraki seviyede bedelin artması yeşil
  kazanç işareti yerine koyu kırmızıyla gösterilir; matematik değişmez.
- Dört eşik (6/9/12/15), sekiz dalın adı ve açıklaması iki dilde okunur.
  Kilitli veya karşılanamayan dala dokunmak yalnız açıklamayı gösterir;
  seçim veya harcama yapmaz. Seçilmiş dallar ve mevcut 25 Akı/seçim
  sıfırlama bedeli korunur. İngilizcedeki “4 seçim /SIFIRLA” kalıntısı
  “4 selections /RESET” olarak düzeltildi; görselin erişilebilir adı da
  iki dilde hazırlanır.
- Safari'de uzun ücretsiz edinim/karşı oyun açıklamasının alt düğmeleri
  kırpması giderildi. Kalıcı modülün Genel sekmesinde açıklama alanı kalan
  yüksekliğe küçülür ve kendi içinde kayar; mevcut 24 kartın görünümü
  korunur. Kısa/dar ekranda tekrar eden özet sayılar İstatistik sekmesine
  bırakılır; açıklama alanına en az80 px ayrılır. Test, üç alt sekmenin de
  en az%99 görünür ve açıklama alanının en az80 px olduğunu kontrol eder.

Ortak boyalı cihaz görseli, ender mavi kimlik, mevcut kart düzeni ve bilgi
panelleri kullanılır. Yeni sanat üretimi veya sanat yönü değişikliği yoktur.
Gerçek para fiyatı, reklam ödülü veya yeni para birimi eklenmedi.

## Kabul senaryoları

`e2e/recoil-cannon-collection.spec.js` gerçek profil/meta-progression yanıtı
ve gerçek kart renderer'ını kullanır. Geçici loopback sunucusu test için
aday runtime'ı kabul eder; istemcinin eşleşen kanonik yanıtı yalnız bellekte
değişir. Kaynak katalog, sezon manifesti veya oyuncu verisi değiştirilmez.

| Durum | Beklenen davranış |
| --- | --- |
| Zirve599 /seviye1 /sıfır cüzdan | Kilitli; 600 zirve ücretsiz koşulu görünür, seçme/yükseltme kapalı; sekiz açıklama incelenebilir |
| Zirve600 /mevcut kupa0 /seviye1 | Kalıcı sahiplik görünür; CAN240/hasar50/çevrim3 sn/kendi bedel16; sonraki bedel+1 maliyet olarak işaretli |
| Zirve600 /seviye15 /dört seçilmiş dal | Seçili dallar4; kendi bedel21; sonraki seviye yok;100 Akı sıfırlama sıfır cüzdanda kapalı |
| TR kilit320×568 /EN kilit393×852 /iki dilde sahiplik320×568 | Kart görseli yüklenir; pencere ve içerik yatay taşmaz; İngilizce ekranda Türkçe harf/metin kalıntısı yok |

Tarayıcı testi kart/yetenek işlem URL'lerine POST yapılmadığını da doğrular.
Hazırlık endpoint'i yalnız atılabilir yerel test profiline veri yazar.
Sunucu kontratı tüm15 seviyede gerçek koleksiyon görünümü, yetenek eşiği/
iki dil ve azami seviyeyi ayrıca kontrol eder.

```
python -m pytest server/tests/test_season_module_acquisition.py server/tests/game/test_beta37_capacity_and_catalog.py server/tests/game/test_recoil_cannon.py -q
pnpm test:client
pnpm test:build
# PowerShell; atılabilir yerel test sunucusuyla:
$env:GRIDSHARD_E2E_RECOIL_CANNON='1'
pnpm exec playwright test e2e/recoil-cannon-collection.spec.js
```

## Son doğrulama

- Chrome2 +Android Chrome2 +Safari2 = **6 PASS**; son koşu3,9 dk.
  Açıklama>=80px ve üç sekmenin>=%99 görünürlüğü son koşuda zorunludur.
  Log `qa_reports/card01-collection-final.log`; önceki geometri denemeleri
  bu kabulün yerine kullanılmaz. TR/EN kart/yetenek görselleri aynı klasörde
  `card01-collection-*` adlarıyla üretilir ve incelendi.
- İstemci **802 PASS**, odaklı sunucu **98 PASS**, build testleri **15 PASS**,
  araç/plan **21 PASS**; import547 dosya/0 sorun. Planların üç check'i ve
  `git diff --check` geçti. Tam sunucu, uzak CI veya fiziksel cihaz kabulü
  iddiası değildir.
- Son normal web build **24b32c866c351d11**. Manifestte aday resim/ses
  binary'leri ve pakette test API'si yok. Kaynak roster24/başlangıç6,
  `planned` kayıt ve 2.4.0/code15 korunur. AAB veya canlı geçiş yapılmadı.
- Windows WebKit/Chrome sayfa bağlantısı kapanışlarında önceden bilinen
  Proactor10054 callback kaydı görülebilir; son test sonuçları6 PASS'tir,
  test sunucusunun PID kaydı kapanışta temizlenmiştir.

## Açık yayın kapıları

Bu kabul, etkin bir 25. kart veya S2 duyurusu değildir. [Motor denge
raporundaki](recoil-cannon-balance-v2.md) koruma savaşlarının kapanışı ve
dayanıklılık dalının değeri, insan karşı oyun denemesi, yoğun savaşta
sanat/efekt bütçesi, fiziksel Android ses/okunurluk ve son imzalı paket
kabulü sürer. CARD-01 `in_progress`; 2.5.0'ın 11 açık maddesi korunur.

## Küçük koleksiyon kartı ·19 Kasım devamı

Kullanıcının telefonda bildirdiği genel kare simge giderildi. `unifiedModuleTile`
artık kalıcı definition_id geçirir. Eski yalnız-ad çağrıları onaylı kanona
bağlanır; açık bilinmeyen kimlik başka kartın resmini alamaz. İki regresyon
testi eklendi; tarayıcı testi yalnız ayrıntıyı değil küçük kartın gerçek
resim yüklenmesini de doğrular.24 koleksiyon/savaş senaryosu PASS; cihazda
recoil_cannon-ne.webp512px yüklendi. Bu değişiklik yeni kartı ana kataloğa
veya gerçek oyuncunun ödülüne kendiliğinden eklemez.
