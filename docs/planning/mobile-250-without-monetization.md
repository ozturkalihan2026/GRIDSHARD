# 2.5.0 — Reklam ve ödeme SDK'larını paket dışında tutma

25 Kasım 2026. Kullanıcı 2.5.1 (17) son Android paketini kabul etti ve
POLICY-01'i kapattı. İmzalı AAB denetimi ile Reklam ve Veri Güvenliği
beyanları tamamlandı. Mağaza sayfası ve Android akışları yayın sonrası
izlenir.

14 Kasım 2026 kullanıcı kararı: yayımlanan **2.4.0 / versionCode 15** değiştirilmez.
Bu düzenleme **2.5.0** kapsamındadır; ayrı 2.4.1 paketi hazırlanmaz.
21 Aralık paket hazırlık hedefi korunur; canlı geçiş S1 kapanışı/ödül doğrulamasından sonradır. S1 24 Kasım–22 Aralık 03.00 TR'dir;
sonrasında düzenleme/dinlenme arası vardır. 28 Aralık S2 yalnız koşullu hedef,
kesin başlangıç ayrıca onaylanacak; paket yayını sezonu açmayacak.

## Kaynak ve paket ayrımı

- `client/src/native-store.js`, reklam/satın alma Java şablonları, npm bağımlılıkları
  ve lockfile korunur. Sunucudaki doğrulama/iade kodları ve geçmiş işlem kayıtları silinmez.
- `config/mobile-distribution.json`, 2.5.0 ve sonrasının dağıtım politikasını belirler.
  Ortam değişkeniyle üretimde yeniden açılmaz; gelecekte açılması ayrı bir kod/politika kararıdır.
- Capacitor yalnız Secure Storage, App, Browser ve Push Notifications eklentilerini alır.
  Play Games, giriş ve bildirim tercihiyle çalışan Firebase korunur.
- Native Purchases ve AdMob eklentileri native bağımlılık listesine alınmaz.
  Doğrudan `play-services-ads` eklemesi, üretilmiş Ad Safety sınıfı/kaynakları ve
  Activity kaydı kaldırılır. Kanonik kaynak şablonları değişmeden kalır.
- Web/mobil derlemesi native mağaza köprüsünü birleştirilmiş JavaScript'e almaz.
  Oyun parası, ücretsiz mağaza, sandıklar ve sunucuda kazanılmış haklar çalışmaya devam eder.
- Manifest birleştirmesinde BILLING ve reklam/AdServices izinleri engellenir;
  AdMob başlangıç metadata'sı kaldırılır. Firebase otomatik başlatması kapalı kalır.

## Yayın kapısı

- [x] Sürüm sınırı, gerçek Capacitor eklenti çözümlemesi ve kaynakların korunması için otomatik kontroller eklendi.
- [x] 2.5 web derlemesinin mağaza köprüsünü dışarıda bıraktığı test ediliyor.
- [x] Son AAB denetimi paket sürümünü kendi HTML varlığından okur; 2.5+ için
  eklenti listesi, DEX sınıfları, obfuscation öncesi R8 mapping adları ve bütün
  modüllerin manifestlerini tarar. Eski 2.4 denetim beklentileri korunur.
- [x] 2.5.0/code 16 imzalı AAB üretildi ve `tools/audit_android_r8.py` denetimi geçti.
- [x] Play Console'da 10 gerçek para ürününde etkin satın alma seçeneği olmadığı doğrulandı.
- [x] Reklam ve Veri Güvenliği beyanları 25 Kasım'da Console'da tamamlandı.
  Reklam beyanı “Hayır, uygulamam reklam içermiyor” olarak kayıtlı.
## Yayın sonrası denetimler

- [ ] Android'de giriş, Play Games, bildirim tercihi, ücretsiz mağaza,
  sandık açma ve eski haklar kontrol edilecek.
- [ ] İncelemeye gönderilen 2.5.1 (17) ve reklam beyanı değişikliği yayımlandıktan
  sonra herkese açık mağaza bilgileri doğrulanacak. Türkiye mağazasında
  “Reklam içerir” etiketi 25 Kasım kontrolünde görünüyordu.

Bu dosya sunucu dağıtımı veya AAB üretimi yapıldığı anlamına gelmez. 2.4.0
imzalı dosyaları, tag'leri ve canlı oyuncu verileri korunur.

## Yerel doğrulama — 14 Kasım 2026

- Dağıtım politikası ve web derlemesi: 18 test PASS.
- Mevcut native reklam/görünüm/yön/Billing regresyonu: 21 test PASS.
- AAB denetimi, bağlı sürüm planı ve veri sınırı: 38 Python testi PASS.
- Mevcut rc.5 / 2.4.0 AAB, güncellenen R8 denetiminde 9 runtime eklentisiyle
  PASS; eski sürüme yeni SDK hariç tutma şartı uygulanmıyor.
- `git diff --check` PASS. GitHub CI çalıştırılmadı; bu sonuçlar yerel kontrollerdir.

## 19 Kasım kontrolü

Kullanıcının hatırlatmasıyla koşul yeniden yayın listesine işlendi. Son
dağıtım/gerçek web paketleme kontrolleri19 PASS; R8 örnekleri, sandık
açıklaması ve yaş/onay43 PASS. Bu kanıt son imzalı2.5 AAB değildir.
`release-r2-evidence.md` içindeki zorunlu son dosya/cihaz/Console kutuları
açık kalır. Kaynak/lockfile ve geçmiş haklar silinmedi; yeni gerçek para
ürünü veya reklam erişimi eklenmedi.

## Gerçek ayrı debug APK ·19 Kasım devamı

İzole2.5 test APK'sında8596 DEX sınıfı ve dört beklenen, runtime keşfedilebilir
eklenti doğrulandı. Reklam/Billing sınıfı/izni ve native mağaza uygulaması yok;
kanonik kaynak dosyası korunuyor. Görünür boot/ayarlar2.5.0 ile metadata aynı;
üretim kimliğiyle bu testten geçilemez. İlgili35 ret/keşif/kopya/R8 kontrolü
PASS. İnceleme kopyası, SHA ve kapsam `release250-native-review-20261119.*`.
Son imzalı AAB ve Console kutuları açık kalır; bu test onları işaretlemez.

## 20 Kasım paket denetimi

Üretim derlemesi beklenen sürümü AAB denetimine geçiriyor. Denetim 2.5.0
ve sonrasında açılış ve ayarlar sürümünü, dört gerekli eklentinin tekil
kaydını ve JavaScript paketinde ödeme köprüsünün bulunmamasını doğruluyor.
DEX bütün modüllerde R8 çıktısıyla karşılaştırılıyor. Bu kuralların
regresyon örnekleri ve mevcut 2.4.0 rc5 arşivi denetimden geçti.
