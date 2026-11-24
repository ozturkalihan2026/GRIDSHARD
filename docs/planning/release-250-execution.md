# 2.5.0 — kalan 11 işin uygulama kaydı

## 24 Kasım · S1 kararlılık paketi

S1 canlıda 24 Kasım saat 03.00'te otomatik açıldı. 2.5.0/code 16
imzalı AAB ve S1 kataloğunu koruyan sunucu paketi üretildi. AAB'de önceki
yükleme sertifikası, S1 müzikleri ve reklam/ödeme bileşenlerinin dışlanması
doğrulandı. Son sunucu imajı yerel PostgreSQL ve Redis ile açılış ve
yedekten geri dönüş testlerini geçti. Canlı sunucu 2.4.0. Sunucu geçişi,
Play Console kabulü ve son imzalı paketin fiziksel cihaz kontrolü bekliyor.

S1 boyunca önceki müzikler çalar. Uzun savaş düzeltmesi yüksek grafik
ayarında 10 dakika 16 saniye boyunca dolu devrelerle sınandı. Bir saniyeye
ulaşan kare aralığı görülmedi. Kare geri çağrıları 2,6 saniye tutulduğunda
animasyon döngüsü 10 adım çalıştı ve savaş saati 3 saniye ilerledi.

Gelişim listesinde 11 ana işin 5'i hazır, 6'sı açık. AUDIO-03 için
macOS WebKit, CARD-01 ve BALANCE-01 için insanlı karşı oyun, QA-01 için
platform performansı ve son paket kabulü açık. POLICY-01'in AAB denetimi
geçti, Console doğrulaması bekliyor. RELEASE-02'nin S1 kararlılık paketi
üretildi. Canlı dağıtım, S1'in ödüllerle kapanışı ve sonraki içerik açılışı
kendi doğrulamalarını bekliyor. S1 paketi sonraki sezonun müziklerini,
modülünü, yeni tekliflerini ve ödüllerini açmaz.

## 24 Kasım · Son kabul kontrolleri

| Madde | Sonuç |
| --- | --- |
| AUDIO-03 | S1 savaş katmanları ve iki yeni bestenin üretim codec'leri masaüstü ve Android Chrome öykünmesinde çözüldü. Aynı test macOS WebKit matrisine dahil. Windows WebKit yapısı AudioContext sunmadığı için burada codec testi atlandı. |
| CARD-01 | Üç tarayıcıda otomatik yön ve yoğunluk, iki tarayıcıda iki istemcili PvP kanıtları güncel. S1 paketi kartı kilitli tutuyor. İnsan maçları ve kartın kendi fiziksel paket kabulü açık. |
| BALANCE-01 | 36 kontrollü maçın veri ve kaynak özetleri doğrulandı. İnsanlı testte iki taraf aynı seviyede oynar ve ikinci maçta desteleri değiştirir. Geri Tepme Topu'nun CAN aşınması ve Lazer karşı oyunu iki oyuncudan alınan gözlemlerle kaydedilir. |
| POLICY-01 | İmzalı AAB'nin sürüm, R8, reklam ve ödeme denetimi geçti. Console'da 10 üründe etkin satın alma seçeneği sıfır. Reklam Kimliği beyanı kapalı, Reklam beyanı açık. |
| QA-01 | İmzalı Android derlemesi salt okunur Pixel 10 emülatöründe 2.5.0/code 16 olarak kuruldu ve açıldı. Windows WebKit'te donma sayısı 0, kare süresi p95 108,5 ms ve boş sayfada p95 17 ms. Savaş ölçümü 34 ms hedefini karşılamadı. Fiziksel cihaz ve macOS ölçümü açık. |

Müzik testi `e2e/battle-audio.spec.js` içinde. Test iki sezon durumunda
üretim codec'lerini kullanır, WAV kaynaklarına erişimi engeller ve yedi
yeni savaş katmanıyla yeni menü bestesinin ses verisini doğrular.

Kullanıcının tercihiyle Android kontrolü PC'de emülatörle yapıldı. İmzalı
AAB, Android bundletool doğrulamasından geçti. AAB'den üretilen geçici
test APK'sı emülatörde 2.5.0/code 16 olarak kuruldu ve ana Android
aktivitesi açıldı. Erişilebilirlik taraması oyun WebView'ını ve ekrandaki
sürüm etiketini doğrulayamadı. Play Console'a paket yüklenmedi. İnsanlı PvP
denemesi ikinci oyuncu hazır olduğunda yapılacak.

## 19 Kasım · Uygulama kaydı

19 Kasım 2026. Kullanıcı bütün açık maddelerin sırayla tamamlanmasını istedi.
Bağımlılıklar korunur; plan satırı veya taslak içerik hazır özellik sayılmaz.
Mevcut100/50 beklemesiz bonus Akım değişmez. Deneyler ayrı referans olarak kalır.

| Sıra | İş | Bu oturumun teslimi / mevcut durum |
| --- | --- | --- |
| 1 | UI-03 — Mühendis Kasası | Dalda hazır. UI-01 önkoşulu uzlaştırıldı;25 benzersiz senaryo ilk24 PASS +Atla yarış düzeltmesi sonrası üç tarayıcı3 PASS ile kapsandı. Son cihaz kabulü açık. |
| 2 | COS-05 — altı sezon kozmetiği | Dalda hazır. Altı özgün SVG,25 öğelik katalog, üç çiftin tekil S2 taslağı; zemin tüm kimlik şeridini kaplıyor. Kaynak/hash/pool ve tarayıcı kabulü kaydedildi. |
| 3 | UI-04 — sezon/takım vitrini | Dalda hazır. Kaynak/kilit/sahiplik/kuşanma, dönem arşivi, gerçek önizleme ve TR/EN dönem günü açıklamaları.24 benzersiz tarayıcı senaryosu. |
| 4 | AUDIO-03 — yeni menü ve savaş besteleri | İki özgün beste, ayrı Android APK ve hoparlör/kulaklık ses dengesi kabul edildi. Menü5/savaş50/SFX100. Güncel APK ile menü ve savaşta arka plan/geri dönüş, yeniden açılış, ayarların korunması ve savaş efekti geçti. macOS açık. |
| 5 | ANALYT-01 — olay ve güvenli rapor | Dalda hazır. Kohort, sıralı geçiş, onay/silme/kapasite, küçük grup bastırması ve PG read-only rapor. Ortak37 test, bunlarla örtüşen gerçek PG18 test ve üç tarayıcı PASS. |
| 6 | CARD-01 — yeni saldırı modülü | Küçük koleksiyon görseli kimliğe bağlandı; telefonda512px yüklendi.24 koleksiyon/savaş ve2 gerçek istemcili otomatik PvP PASS; native59,4FPS ve yeni ses doğrulandı.544/176 eski denge aynı. İnsan PvP ve nihai paket açık. |
| 7 | BALANCE-01 — denge raporu | Yeni36 kontrollü AI denemesi: arena3/6/9, seviye farkı−2/0/+2, iki taraf ve iki kart. İnsan/popülasyon seçilme oranı uydurulmuyor. Rapor/negatif doğrulama hazır; CARD-01 bağımlılığı ve insan karşı oyun kabulü açık. |
| 8 | OPS-02 — kapatma/rollback | Dalda hazır. Atomik hot-pause, kazanılmış hak claim/replay, genel dönem/hash/bütçe kapısı ve uyumsuz rollback kontrolü;54 odaklı PASS. Geniş sunucu2420 PASS/1 haricî Redis SKIP. Runtime takvimi boş; canlı işlem yok. |
| 9 | POLICY-01 — ücretsiz paket | Gerçek ayrı2.5 debug APK8596DEX/4 eklentiyle reklamsız/ödemesiz denetimi geçti; kaynak korunur. Eklenti keşfi, görünür sürüm ve ret sınırları35 PASS. Son imzalı AAB/Console açık. |
| 10 | QA-01 — ortak kabul | Android yaşam döngüsü ve önceki gerçek WebView kare bütçesi geçti. Geri tepme yön ve yoğunluk testleri Windows WebKit dahil üç tarayıcıda geçti. Windows genel kare bütçesi 134,5 ms p95 ile açık. macOS CI sonucu bekliyor. |
| 11 | RELEASE-02 — yayın hazırlığı | Somut release-r2-evidence.md ve iki dilli mesaj taslağı hazır; eski izole aday aracı kullanılır. İnsan/native/Console/CI ve gelecekte S1 kapanışı açık; erken mesaj/yayın yok. |

Liste uygulama sırasıdır; bilgi bağımlılığı gerektiren küçük ortak işler
önce yapılabilir. Backlog'daki gerçek durumlar tek kaynaktır. Her işin kod,
test ve kanıtı oluşmadan `branch_ready`/`done` yazılmaz.

## Korunan yayın sınırı

24 Kasım kararıyla 2.5.0 kararlılık yayını S1 sırasında yapılabilir. Canlı
geçiş öncesinde uzun savaş düzeltmesi ve Android paketi doğrulanır. S1,
24 Kasım 03.00–22 Aralık 03.00 Türkiye saati takviminde mevcut ödül
kataloğuyla devam eder. Yeni müzikler, modül, teklifler ve ödüller kendi
onaylı açılış koşullarını izler. 28 Aralık S2 için koşullu hedeftir.

Telefon yeniden bağlandıktan sonra güncel ayrı test APK’sı ile ses yaşam döngüsü
kontrolleri tamamlandı. Cihaz ve Console kabulü ayrı doğrulanır. S1
kapanışının sonucu, sezon sonunda canlı verilerle kaydedilir.
Bu kapılar için önce kalan somut yazılım/artefakt hazırlığı tamamlanır.

## Son dal durumu

11 özgün ana işin5’i branch_ready,6’sı in_progress. LIVE-01 önkoşulu da
branch_ready; bu2.6 yayınlandığı veya S2 açıldığı anlamına gelmez. Açıklar:
AUDIO-03, CARD-01, BALANCE-01, POLICY-01, QA-01, RELEASE-02. Son insan/cihaz
kabulleri ve platform performansı tamamlanmadan hepsi bitti denmez.

Araç regresyonunda Windows UTF-8 okuması ve genişleyen onaylı stok için
eski beklentiler düzeltildi;12 odaklı test PASS. Tarihsel15 öğelik S1
stok yetersizliği ayrıca negatif testte korunur; shop_collection desteği
yeni mağaza adaptörünü ifade eder, eski sezon tahsisini değiştirmez.

Son geniş yerel araç regresyonu 259 PASS, istemci 815 PASS, önceki
dağıtım/build 19 PASS.
Bunlar CI veya son imzalı AAB sonucu değildir. Windows UTF-8 katalog okuması
düzeltildi; altı yeni onaylı sanat öğesi stok hesabında görülür, donmuş S1
tahsisleri/ödül miktarları korunur.

Son klavye kabulü Tab/Shift+Tab dahil12/12 PASS (2,2 dk). Önceki yön/ses/
yoğunluk18/18 PASS (7,9 dk) tarihsel kapsamındadır. Son yaşam döngüsü kaynağında
26 koşu21 PASS/1 SKIP/4 FAIL; ses/PvP tekrarı7 PASS/1 SKIP. Ayrı 19 Kasım
WebKit hareket tekrarının başarısızlığı kendi kaynak hash'iyle arşivlenir.
Test için açılan ayrı PostgreSQL kümesi kapatıldı; etkin test süreci kalmadı.

## Telefon kapandıktan sonra sürdürülen kod

Kullanıcı fiziksel testi sonlandırıp bilgisayardaki kodlama ve düzenlemelerin
sürmesini istedi. Native App yaşam döngüsü, geç focus/snapshot ve geç dinleyici
kaldırma yarışlarıyla test edildi;9 odaklı/814 istemci PASS. Paket inceleme
aracı gerekli eklentilerin gerçek tanım/annotation/constructor'ını da doğrular;
üretim kimliği, yanlış görünen sürüm ve yinelenen eklenti dahil35 odaklı araç
kontrolü geçti. Kabul edilmiş APK'nin dosyaları korunur; yeni kod fiziksel
onay almış sayılmaz. Ayrıntı `release250-native-review-20261119.md`.

İki istemcili PvP kanıtı `report_recoil_pvp.py` ile kaynak, olay, yeniden
bağlantı ve sonuç bakımından denetlenir;10 test PASS. Kendi CAN bedeli16'dır,
fakat düşman hasarı sonrası uygulanan aşınma en az1CAN bırakır. Test beklentisi
bu mevcut kurala uyarlandı. 19 Kasım WebKit gözlemi ayrı dosyada kendi
kaynağına bağlı olarak saklanır.

## 20 Kasım · hareket ve paket doğrulaması

Geri Tepme Topu gecikmiş karelerde animasyonun başlangıcını ilk uygulanan
pozdan alıyor. Üç tarayıcıda yön, kayma ve yoğunluk kontrolleri 6/6 geçti.
CI matrisine eklendi. Windows WebKit genel kare bütçesi ve macOS CI
doğrulaması bekliyor.

Üretim AAB denetimi beklenen sürümü, görünen sürüm metinlerini, gerekli
eklenti setini, bütün modüllerin DEX dosyalarını ve JavaScript ödeme
köprüsünü kontrol ediyor. Mevcut 2.4.0 rc5 AAB ve ayrı 2.5 test APK'sı
yeniden denetlendi. Son imzalı 2.5.0 paketi ve Play Console açık.

Paket ve S1 kapanış testleri 102 PASS ve 2 SKIP verdi. S1 ödül stoğu
denetimi geçti. Gerçek S1 kapanışı ve ödül teslimi sezon sonunda doğrulanacak.

## 20 Kasım · yerel CI ve sezon ödül yolu

GitHub CI kotası dolduğu için karşılık gelen denetimler yerelde çalıştırıldı.
Python aktarım denetimi göreli araç aktarımlarında çöküyordu ve sunucu
testlerinin CI komutu depo kökünden çalıştırılmadığı için araç paketini
bulamıyordu. Her iki sorun düzeltildi. Üretilen dört rapor güncellendi.
Denge kayıtlarının kullandığı ekonomi sonuçları aynı kaldı ve kaynak
özetleri doğrulandı.

| Yerel denetim | Sonuç |
| --- | --- |
| İstemci ve yayın araçları | 815 istemci, 260 araç testi geçti. Web derlemesi ve kaynak arşivinin SHA-256 doğrulaması geçti. |
| Sunucu ve kalıcılık | Windows Python 3.12 koşusunda 2.322 geçti, dış servis isteyen 99 test atlandı. Ayrı PostgreSQL 17 ve Redis 7 koşusunda 135 test geçti. Bu koşuların kapsamı örtüşür. |
| Docker ve Caddy | Üretim ve bakım imajları oluşturuldu. Caddy doğrulaması, uygulamayı açma, yeniden başlatma ve yedekten geri dönüş geçti. |
| Uyumluluk ve maç | Eski istemci için 10 HTTP senaryosu, 2.3.0 sistem duyurusu, S1 botları 6/6, iki istemcili PvP 3/3, Geri Tepme Topu 6/6 geçti. |
| Tarayıcı işlevleri | İlk geniş koşu 113 geçti, 7 atlandı, 8 başarısız oldu. İlk başarısızlıkların tamamı hedefli tekrarlarda geçti. Geri düğmelerinin sayımı 3/3, çekirdek yıkımı 3/3, WebKit gezinme 4/4 ve diğer üç WebKit senaryosu 3/3 geçti. |
| Sezon ödül yolu | Kademe ve deneyim metinlerine ayrı sütun verildi. Geri düğmesi kayan listenin altında. Üç tarayıcı, iki dil ve 320/393 px için gerçek ödül makbuzları ve 40 satırın yerleşimi 12/12 geçti. |
| Kare bütçesi | Masaüstü ve Android Chrome öykünmesi geçti. Windows WebKit genel savaş ölçümü 145,5 ms p95 ile 34 ms sınırını karşılamadı. macOS ölçümü bu ortamda yapılmadı. |

Ham koşular ve ekran görüntüleri yerelde
`qa_reports/local-ci-250-20261120` altında.

24 Kasım tekrarında ayrı bir PostgreSQL 16 veritabanında S1 otomatik açılış,
dört haftalık takvim, kapanış işleminin yeniden denenmesi ve tek seferlik
ödül teslimi kontrolleri 4/4 geçti. Kaynak bütünlüğü, sürüm takvimi ve
teslim planı kontrolleri geçti.
