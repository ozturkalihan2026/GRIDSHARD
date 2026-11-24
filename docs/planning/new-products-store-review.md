# POLICY-01 · Ücretsiz 2.5.0 yayın kontrolü

19 Kasım 2026 kaynak/politika incelemesi. Görev son imzalı AAB, gerçek cihaz
ve Console kabulü beklediği için in_progress kalır. Bu belgede yayın,
mağaza beyanı veya kullanıcı hesabı üzerinde işlem yapıldığı ileri sürülmez.

## Kaynak ve paket hazırlığı

- Üç yeni teklif yalnız kazanılan Devre Kredisiyle; yeni premium/reklam/gerçek
  para edinimi yok. Draft teklifler otomatik yayımlanmaz. Garanti/olasılık
  açıklaması ve uygun parça havuzu sunucu snapshot'ına bağlıdır.
- `config/mobile-distribution.json` sınırı2.5.0; AdMob ve Native Purchases,
  native mağaza köprüsü, BILLING ve reklam/AdServices izinleri paketten çıkar.
  Kaynak şablonları, eski işlem/iade kayıtları ve kazanılmış haklar korunur.
- Kaynak sürümü2.4.0/code15 kalır. Bu sürümün eski paketini2.5 SDK temizliği
  kanıtı diye denetlemek doğru değildir. Son2.5 imzalı AAB'nin tüm modülleri,
  DEX/R8 adları ve birleştirilmiş manifesti ayrıca kontrol edilecek.
- Yerel dağıtım/paketleme19 PASS; R8 örnekleri/sandık/yaş-onay43 PASS.
  Bunlar gerçek son imzalı dosya veya Play inceleme sonucu değildir.

## Resmî kaynaklarla kontrol edilen beyanlar

- Reklam beyanı uygulamanın gerçek reklam durumuyla eşleşmeli; Google etiketi
  ayrıca doğrulayabilir. Yeni SDK temizliği, rozetin hemen kalkacağı garantisi
  vermez. [Google: uygulamayı incelemeye hazırlama](https://support.google.com/googleplay/android-developer/answer/9859455?hl=en).
- Veri Güvenliği formu SDK'ları ve dağıtılan sürümlerin toplam davranışını
  kapsar. İsteğe bağlı yetişkin analitiği eklendiğinde “hiç veri toplanmıyor”
  sonucu otomatik çıkarılamaz; onay, etkileşimler, takma kimlik, saklama/silme
  ve aktif eski sürümler birlikte değerlendirilir. [Google: Veri Güvenliği](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en).
- Ödeme politikası ücret alınan dijital içerik akışlarını düzenler. Bu
  sürümde yeni gerçek para ödemesi/başka ödeme sitesine yönlendirme eklenmez;
  eski ürün durumları Console'da ayrıca doğrulanır. [Google: Payments](https://support.google.com/googleplay/android-developer/answer/9858738?hl=en).

## Yayın gününün somut dış kapıları

1. Son AAB'de `tools/audit_android_r8.py` PASS; kaynakların korunduğu kontrolü.
2. Telefonda giriş/Play Games/bildirim tercihi/ücretsiz mağaza/kasa ve eski
   haklar. SDK olmadan bekleyen eski ödemenin otomatik kurtarılacağı vaat edilmez.
3. Console ürünleri, reklam beyanı, Veri Güvenliği, hedef kitle, derecelendirme,
   gizlilik sayfası ve mağaza görselleri yayımlanacak gerçek paketle eşleşir.
   Hedef kitle ücretsiz olmaktan türetilmez. Bu inceleme beyanları değiştirmedi.
4. Bütün aktif kanallardaki eski paketler ve yayından sonra herkese açık
   rozetler kontrol edilir. Gerekiyorsa Google desteğine somut paket/deklarasyon
   kanıtıyla gidilir; kod temizliği hesap genelindeki bir beyanı kendiliğinden çözmez.

Yayın gününde resmî sayfalar yeniden doğrulanacak. Ücretsiz olmak satıcı
statüsüne ilişkin otomatik bir karar veya memuriyet değerlendirmesi değildir;
burada böyle bir hukuk sonucu çıkarılmamıştır.

## Ayrı 2.5 Android inceleme APK'sı

`release250-native-review-20261119.md` kapsamındaki gerçek debug APK,8596
DEX sınıfı ve dört beklenen eklentiyle ücretsiz paket denetiminden geçti.
BILLING/reklam izinleri ve SDK sınıfları yok; kaynak köprü korunuyor.
`audit_mobile_review.py` ayrıca eklenti sınıfı/constructor/runtime annotation,
tekil metadata ve görünür açılış/ayar sürümünü kontrol eder. Üretim uygulama
kimliği, eksik eklenti, SDK/izin sızıntısı, paketlenmiş köprü ve kaynak kaybını
reddeden sınırlar eklendi; ilgili35 araç testi PASS. İnceleme APK'sı son
imzalı AAB veya Play Console sonucu sayılmaz. Sonraki App yaşam döngüsü kodu
bu kabul edilmiş dosyanın üzerine yazılmadı; yeni cihaz build'i ayrı hazırlanır.
