# QA-01 · 2.5.0 ortak kabul matrisi

25 Kasım 2026. Zorunlu tarayıcı performans kapsamı masaüstü Chromium ve
Android Chrome öykünmesidir. WebKit ölçümleri yerel tanı için saklanır.
Kullanıcı 2.5.1 (17) imzalı AAB'yi son Android paketi olarak kabul etti.
QA-01 kapandı. Fiziksel cihazda açılış ve Play Games, yayın sonrası izlenir.

19 Kasım 2026. Chromium masaüstü, Pixel7 Chrome ve iPhone15 WebKit
öykünmesi yerel yazılım kontrolüdür; gerçek native Android/iPhone kabulü
değildir. Kaynak hâlâ2.4.0; gelecek içerik testleri yalnız izole loopback
fixture'ında açılır. Canlı oyuncu veya paket değiştirilmez.

| Kapsam | Kanıt / sonuç |
| --- | --- |
| Koleksiyon odak/dokunma/dil | TR/EN ×320x568/393x852 ×3 tarayıcı12 PASS. Uzun ad,44px hedef, yatay taşma, azaltılmış hareket, Tab/Shift+Tab döngüsü, Escape ve odağın çağırana dönüşü; önizleme PUT/edinim yapmaz. |
| Koleksiyon görünümü | UI-04 gerçek API'li21 sezon +3 takım senaryosu ayrı koşularda PASS; kaynak/kilit/sahiplik/kuşanma/arşiv açıklamaları. `collection-showcase-250-acceptance.md`. |
| Kasa / teklif durumları | `engineer-case-ui-250-acceptance.md`, `shop-ui-250-acceptance.md`, `shop-offers-250-acceptance.md`: yükleme/boş/hata/yeniden deneme, geçersiz seçim, çift tıklama, çevrimdışı ve tek teslim kanıtı. Önceki koşuların kapsamı kendi belgelerindedir. |
| Sanat ve kimlik şeridi | Altı özgün sezon SVG'si, profil/takım bağlamı; zemin kupa bölümü dahil tüm kimlik şeridini kaplar. `art-2.5.0-acceptance.md`. |
| Ses |806 istemci testi; gerçek mixer tarayıcı5 PASS/1 Windows WebKit AudioContext SKIP.12 kaynak/24 mobil codec; varsayılan menü5/savaş50 ve kayıtlı tercihler korunur. Son cihaz/mix açık. |
| Savaş kare bütçesi | İlk ortak koşuda Chromium/Android PASS, Windows WebKit FAIL. Eşikler değiştirilmedi; bu başarısızlık başarılı sonuçla örtülmez. İzole tekrar ve platform ayrımı aşağıda kaydedilir. |
| Sunucu / kalıcılık | Son geniş yerel koşu2420 PASS/1 haricî Redis SKIP; gerçek PostgreSQL16 loopback dahil. CI çalıştırılmış sayılmaz. |

Odak kontrolü ilk12 senaryoda başarısız oldu. Native dialog'un Tab turunda
odağı belgeye düşürdüğü sınırda yalnız koleksiyon penceresine döngü eklendi;
gizli/inert/disabled kontroller dahil edilmez. Escape'in native kapanışı ve
geri odak davranışı korunur. Düzeltmeden sonra aynı12 senaryo geçti.

Savaş süresi/gelir/100-50 bonusu değişmez. Performans kapısı için bütçe,
ölçüm süresi, beklenen FPS veya test kalitesi düşürülmez. Windows WebKit
sonucu macOS Safari veya gerçek iPhone performans kanıtı yerine geçmez.
Ortak kare kapısı çözülmeden QA-01 `in_progress` kalır.

Yerel ham günlükler `qa_reports/qa250-accessibility-frame-final.log`,
`qa_reports/release250-server-final6.log`, `qa_reports/release250-client-final.log`
altındadır. Tekrarlanabilir test ve kabul belgeleri Git'tedir; geçici günlükler
CI kanıtı olarak etiketlenmez. Fiziksel cihaz işi kullanıcının önceki isteğiyle
sonlandırılmıştır; bu oturumda yeniden kurulmadı veya yapılmış sayılmadı.

## İzole WebKit tekrarı

Aynı yüksek grafik ve değişmeyen bütçeyle, başka ağır test çalışmadan
tekrar başarısız: p95 kare148,5ms, ortalama8,3FPS, jank oranı1,0,
donma0. Aynı koşudaki boş sayfa tabanı p9517ms. Metot/tik ölçümleri
bu farkın nedenini tek başına kanıtlamaz; bir ürün veya sürücü nedeni
kesinleşmiş gibi yazılmaz. Bütçeyi düşürme, testi atlama veya grafik
kalitesini zorlayarak geçirme yapılmadı. `qa250-webkit-frame-observation.json`
her iki koşunun metrik/kaynak özetini saklar;
`qa_reports/qa250-webkit-frame-isolated.log` ham kayıttır.

Bu Windows WebKit sonucu 19 Kasım'daki tanı ölçümüdür. Son Android cihaz
ölçümü yayın sonrası kontrollerde izlenir.

Son erişilebilirlik koşusu: iki yönlü Tab kontrolü dahil12/12 PASS (2,2 dk),
`qa_reports/qa250-accessibility-final.log`. Son araç228, istemci806 ve
dağıtım/build19 PASS. İzole WebKit FAIL ayrı kalır; toplam süreç exit1
bu başarısız ölçümden gelir, erişilebilirlik testleri başarısız değildir.

## 19 Kasım devamı · gerçek Android ve kart düzeltmesi

Ayrı paketli Android WebView'de yüksek grafik/perspektifle59,4FPS,
p9516,5ms, donma0 ve aynı bütçede PASS kaydedildi. Recoil küçük koleksiyon
kartı512px gerçek resim yüklüyor. Küçük karttaki kimlik kaybı giderildi;
24 koleksiyon/savaş tarayıcı senaryosu aynı koşuda PASS. Otomatik iki oyunculu
kontrol ayrıca2 PASS. Native kanıtın tam kapsamı `release250-native-review-20261119.*`.

Native App yaşam döngüsü bağlantısı 814 istemci ve 9 odaklı testten geçti.
20 Kasım'da Android arka plan, geri dönüş ve yeniden açılış kontrolü de geçti.
Ölçümler `release250-native-lifecycle-20261120.json` dosyasında. Windows
ayrıştırma kaydı `qa250-webkit-diagnosis.md`. Performans eşikleri aynı.
