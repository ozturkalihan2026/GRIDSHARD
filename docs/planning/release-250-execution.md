# 2.5.0 — kalan 11 işin uygulama kaydı

## 25 Kasım · Geliştirme listesi kapatıldı

2.5.0'a bağlı açık geliştirme maddesi kalmadı. Kullanıcı mevcut imzalı
2.5.1 (17) AAB'yi 2.5 serisinin son Android paketi olarak kabul etti.
RELEASE-01 kaydı önceki 2.4.0 yayını ve canlı S1 başlangıcıyla tamamlandı.

- **BALANCE-01 tamamlandı.** Kullanıcı insanlı denge testini kabul
  kapsamından çıkardı. Kontrollü motor sonuçları ve iki oturumlu PC
  maçları kanıt olarak kaldı. Gerçek oyuncu istatistikleri canlıda izlenir.
- **POLICY-01 tamamlandı.** İmzalı AAB'nin reklam/ödeme denetimi ve Play
  Console beyanları doğrulandı. Herkese açık mağaza bilgileri yayın sonrası
  kontrol edilir.
- **QA-01 tamamlandı.** Kullanıcı son Android paketini kabul etti. Paket
  ve yerel test kanıtları mevcut. Yayın sonrası açılış, Play Games ve
  ücretsiz ödül akışları izlenir.
- **RELEASE-02 dalda hazır.** Kaynak ve operasyon hazırlığı iş listesinden
  kapatıldı. Canlı adımlar [yayın takip kaydında](release-r2-evidence.md).

2.5.1 günlük ödül düzeltmesini içeriyor. Play yayını, 22 Aralık saat
03.00 TRT S1 kapanışı ve gerçek ödül teslimi, 28 Aralık saat 03.00 TRT
hedefli S2 canlı kurulumu ve açılışı operasyon takibinde. Son Android
paketinde Geri Tepme Topu'nun S2 görsel ve ses varlıkları bulunmuyor.

## 25 Kasım · Platform kapsamı ve kapanan kabuller

macOS yayını ve macOS WebKit kabulü iş listesinden çıkarıldı. Zorunlu
tarayıcı CI matrisi masaüstü Chromium ve Android Chrome öykünmesini
çalıştırıyor. WebKit yerel tanı projesi olarak bulunuyor. Savaş kare bütçesi
eşikleri değişmedi.

- **AUDIO-03 dalda hazır.** Fiziksel Android hoparlör/kulaklık, arka plan ve
  geri dönüş testleri tamamlandı. Menü bestesi ve yedi savaş katmanının
  16 OGG/AAC dosyası 2.5.0 (16) ve 2.5.1 (17) imzalı AAB'lerde kaynak
  özetleriyle eşleşti.
- **CARD-01 dalda hazır.** Kullanıcı Geri Tepme Topu'nu telefondaki test
  paketinde denediğini teyit ederek kart kabulünü kapattı. Dört PC maçı
  mevcut teknik kanıta eklendi. Canlı S2 kataloğu ve son dağıtım kontrolü
  RELEASE-02 kapsamında.

Dört ana madde açık. BALANCE-01 insanlı karşı oyunu, POLICY-01 Play
incelemesi sonrası mağaza bilgileri ve ücretsiz akışları, QA-01 son Android
paketi ve cihaz kabulünü, RELEASE-02 canlı S1 ödül teslimi ve S2 kurulumunu
kapsıyor. Aşağıdaki eski kayıtlar o tarihteki durumu gösterir.

## 25 Kasım · 2.5.1 Play incelemesi ve beyanlar

Play Console'da Reklam beyanı “Hayır, uygulamam reklam içermiyor” olarak
kayıtlı. Reklam ve Veri Güvenliği, Uygulama içeriği ekranında tamamlanan
beyanlar arasında. Yayın özetinde 2.5.1 (17) üretim sürümü ile reklam
beyanı değişikliği incelemede görünüyor. 2.5.0 (16) herkese açık ve Türkiye
mağaza sayfasında “Reklam içerir” etiketi hâlâ görünüyor.

POLICY-01'in Console beyan adımı tamamlandı. Play yayını sonrası etiketi
ve gerçek cihazda ücretsiz akışları doğrulama adımları açık. 2.5.1 günlük
ödül düzeltmesi bu incelemeye dahildir. S2'nin canlı kurulumu, son paket
kabulü ve diğer beş ana madde açık.

## 24 Kasım · S1 kapanışı, S2 ödülleri ve günlük ödül düzeltmesi

S1 22 Aralık 2026 saat 03.00 TRT'de kapanır. Var olan sunucu görevi dört
haftalık turnuvayı, sezon sıralamasını ve takım turnuvasını kalıcı kapanış
kayıtlarıyla işler. Kazanılmış haklar Mesaj Kutusu'na taşınır. Botlar ödeme
almaz ve tamamen botlara denk gelen ödül paketleri planın sonuna eklenir.

S2'nin açılış hedefi 28 Aralık 2026 saat 03.00 TRT. Yeni dönem akışı S1
başlangıç ayarını korur ve altı günlük aradan sonra incelenmiş S2 takvimine
geçer. Canlı çalıştırmada S1 kapanış işlemi başarıyla tamamlanıp kayda
geçmeden S2 açılmaz. S2 katalog, ekonomi ve modül kabulü de gereklidir.
Canlıda şu an S1 ve 2.5.0 (16) etkin. S2 içeriklerinin oynanacağı Android
paketinin ayrıca hazırlanması ve doğrulanması gerekiyor. Mevcut 2.5.0 (16)
AAB, Geri Tepme Topu'nun Android görsellerini ve seslerini içermiyor.

Yedi S2 kaynağının hazırlama çıktısı `qa_reports/s2-20261228-staged-rewards`
altında. Sezon yolu, lider panosu, takım turnuvası ve dört haftalık turnuva
yerleşimleri hazır. Altı oyuncu ve üç takım kozmetiği S1 stokuyla çakışmıyor.
İlk üç hafta Zırh, Onarım ve Güçlendirici parçaları dağıtılır. Bu haftaların
toplamı 7.140 Devre Kredisi, 525 Akı ve 234 modül parçası. Dördüncü haftada
Kırık Halka seti var. İnceleme takvimi taslak, üretim takvimi henüz kurulmadı.
Canlı veritabanında salt okunur sayımda bu dokuz kozmetiğin sahiplik
kaydı sıfır çıktı. S1'in son saniyede açık, 22 Aralık sınırında kapalı
olduğu canlı ayarlardan doğrulandı.

Günlük ve sezonluk emir ile günlük giriş ekranı, ödül onayı ve bakiyeyi
POST yanıtından gösterir. Koleksiyon ve kutu yenilemeleri arka planda
sürer. Yerel istemci paketi 820 test, PostgreSQL 16 ile sezon ve ödül
kapsamı 92 test geçti. Gerçek tarayıcı testinde başarılı günlük giriş
ödülü, koleksiyon ve Mesaj Kutusu istekleri tutulurken kartı ve bakiyeyi
güncelledi. İmzalı Android düzeltme adayı
`deliverables/2.5.1-20261124-daily-reward/GRIDSHARD-2.5.1-17.aab` üretildi.
Bundletool, 2.5.1/code 17, önceki imza sertifikasıyla eşleşme ve reklam/ödeme
denetimi geçti. Aday Play'e yüklenmedi. İki oyuncuyla denge, macOS ve Play
Console beyanı açık.

Güncel kaynakla Geri Tepme Topu'nun tarayıcı matrisi 20/20 ve araç
testleri 260/260 geçti. Genel sunucu koşusunda 2.326 test geçti, PostgreSQL
ve ortam gerektiren 99 kontrol atlandı. İzole PostgreSQL sezon ve ödül
sonucu bu genel koşudan ayrıdır.

PC'de iki ayrı oyuncu oturumuyla dört özel maç oynatıldı. Her eşleşmenin
ikinci maçında ana silahlar yer değiştirdi. Dört maç çekirdek yıkımıyla
bitti. İki istemci aynı olayları ve sonucu aldı. Geri tepme CAN bedeli
doğrulandı ve kendi CAN'ı 1'in altına inmedi. İlk iki maçta Darbe Topu'na
karşı Geri Tepme Topu 2–0 kazandı (58,3 ve 49,7 sn). İki tarafta da EMP
kullanılan eş nadirlikteki Ray Topu eşleşmesi 1–1 bitti (104,7 ve
69,4 sn). Küçük PC örneğiyle kart istatistikleri değiştirilmedi. İki
oturumu da ajan yönetti. Kanıt `qa_reports/pc-recoil-s2` altında.

## 24 Kasım · Canlı yayın ve PC kabulü

Google Play üretim kanalı 2.5.0 (16) sürümünü 24 Kasım 19.46 TRT'de
kullanılabilir gösterdi. Canlı sunucu 19.07 TRT'de 2.5.0 olarak
doğrulandı. Bu dağıtım S1 turnuva kaydı ve savaş kararlılığı düzeltmelerini
içeriyor. S1 22 Aralık 03.00 TRT'de kapanacak. S2 için 28 Aralık 03.00 TRT
koşullu hedef ve ayrıca açılış onayı gerekiyor.

| İş | PC doğrulaması | Kalan kabul |
| --- | --- | --- |
| AUDIO-03 | 12 ses dosyasının teknik denetimi geçti. Menü bestesi ve yedi savaş katmanının üretim codec'leri mevcut Chrome testlerinde çözüldü. | macOS WebKit ses testi. Windows WebKit yapısı `AudioContext` sunmadı. |
| CARD-01 | Son yayının kaynak adayında yön, yoğunluk, gerçek maç protokolüyle iki istemcili karşı ateş ve yeniden bağlantı testleri 8/8 geçti. | İki insanla karşı oyun ve kartı içeren sezon paketinin kabulü. |
| BALANCE-01 | 36 kontrollü maçın sonuçları ve iki istemcide tutarlı CAN aşınması kaydedildi. | Eşit seviyeli iki oyuncuyla deste değişimli maçlar. |
| POLICY-01 | Yayımlanan sürüme ait imzalı AAB'nin R8, SDK ve izin denetimi geçti. Console'da 10 ödeme ürününün etkin satın alma seçeneği yok. Eski test sürümlerinin reklam için kullandığı canlı sunucu kapısı devre dışı. | Console Reklam beyanı hâlâ Evet. Beyan, Veri Güvenliği, mağaza rozeti ve son native akışların kabulü açık. |
| QA-01 | Yayımlanan imzalı AAB bundletool ile doğrulandı. AAB'den PC testi için türetilen APK Pixel 10 emülatörüne 2.5.0/code 16 olarak kuruldu. Açılışta 2.5.0 etiketi ve ardından operatör kayıt ekranı görüntülendi. | macOS WebKit kare bütçesi, son paketin gerçek cihaz kabulü ve Play Games ile oturum açma açık. Windows WebKit'te son savaş ölçümü p95 108,5 ms ve hedef 34 ms. |
| RELEASE-02 | İzole PostgreSQL 16'da 51 test geçti. Bunlar 80 sezon ödül hakkının yedek ve geri yüklemede korunmasını, S1 başlangıç/kapanışını, bot ve takvim koşullarını kapsıyor. S2 ödül ve takvim taslaklarının denetimi geçti. | Canlı S1 kapanış makbuzları, kalan kabul maddeleri ve S2 açılış onayı. |

Yerel test günlüğü `qa_reports/battle-live-20261124/250-pc-season-acceptance-pg16.log`.
Emülatör açılış etiketi `qa_reports/battle-live-20261124/250-pc-retry-2.png`.
Sistem bildirimleri kapandıktan sonra `250-pc-confirm.png` ve
`250-pc-confirm.xml` kayıt ekranının WebView içinde açıldığını, Play Games
ve misafir düğmelerinin ekranda yer aldığını doğruluyor.
Son AAB ve sunucu geçişinin kimliği `CODEX_CHECKPOINT.md` dosyasında.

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
