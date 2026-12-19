# GRIDSHARD · Altı sürümlük içerik planı

2.9.0 yayında. Bu plan, Sezon 7’nin belirlenen açılışını koruyarak **2.10.0–2.15.0 ve Sezon 7–12** için paket, etkinlik, ödül ve üretim hedeflerini belirler. Tarihler yayın hedefidir. Modül istatistikleri, ödül miktarları ve müzik miks değerleri üretim ve kabul testlerinin başlangıç değerleridir.

**Hataların giderildiği ara sürümler olabilir.** Örneğin 2.10.1, 2.10.0’dan sonra çıkan bir düzeltme paketi olabilir. Altı özellik sürümünün sırası ve sezon takvimi ayrı izlenir. [Sürümleme kuralı](../SURUM_VE_GUNCELLEME_MESAJLARI.md)

Oyun araştırması, üç yeni etkinliğin kuralları, sezon ve turnuva ödüllerinin tam listeleri ile sanat briefleri [etkinlik ve ödül tasarımı belgesinde](s7-s12-event-and-reward-design.md) tanımlanır.

## Paket ve sezon takvimi

Sezonlar 28 gün sürer. S6 sonrası onaylı 14 günlük ara korunur. S7–S11 kapanışlarından sonra bu plan yedi günlük ara öngörür. Sezon ve etkinlik sınırları Türkiye saatiyle **03.00**. Bitiş anında yeni giriş kapanır. Başlamış savaşlar sonuçlanabilir, önceden kazanılmış ödüller teslim edilebilir.

Paket hedefinden iki hafta önce kapsam ve ödül bütçesi kapanır. Bir hafta önce Android kabul adayı çıkar. Paket dağıtımı ile sezon açılışı arasında 7 gün gözlem hedeflenir. Açılış önceki sezonun ödül tesliminden ve içerik kabulünden sonra yapılır.

| Sürüm | Paket yayın hedefi | Sezon açılış–kapanış | Bu paketin ana teslimi |
| --- | --- | --- | --- |
| **2.10.0** | 28 Haziran 2027 | S7 · 5 Temmuz–2 Ağustos 2027 | Kırılma Noktası kabulü ve Takım İkmali’nin hafta sonu hedefi |
| **2.11.0** | 2 Ağustos 2027 | S8 · 9 Ağustos–6 Eylül 2027 | Devre Seferi’nde iki ödül rotası, **Sekiz Hamle**, menüde çalan parça bildirimi |
| **2.12.0** | 6 Eylül 2027 | S9 · 13 Eylül–11 Ekim 2027 | **Kilit Topu** · Efsanevi saldırı ve ücretsiz deneme, Sekiz Hamle’nin dönüşü |
| **2.13.0** | 11 Ekim 2027 | S10 · 18 Ekim–15 Kasım 2027 | **Darbe Payandası** · Efsanevi savunma ve koruma senaryosu, **Sinyal Hattı** |
| **2.14.0** | 15 Kasım 2027 | S11 · 22 Kasım–20 Aralık 2027 | **Kırılan Hat** savaş müziği, Kırılma Noktası’nda çift rota hedefi, Sinyal Hattı’nın dönüşü |
| **2.15.0** | 20 Aralık 2027 | S12 · 27 Aralık 2027–24 Ocak 2028 | **Karşı Atış Topu** · Efsanevi saldırı ve ücretsiz deneme, **Deste Bayrağı** |

**Sezon açılış kuralı.** 2.10.0 hazırlığında S7, S8 ve S11’e onaylı etkinliklerle açılabilen sezon profili desteği eklendi. Bu profilde etkinlik kimlikleri ve haftaları yayımlanan takvimle bire bir eşleşir. S7 için Akım Fırtınası, Kırılma Noktası ve Takım İkmali’nin hafta sonu hedefi birlikte aranır. Önceki kapanışın ödül teslim kaydı, onaylı ekonomi ve yedi ödül kaynağı ile uyumlu sürüm doğrulanır. S9, S10 ve S12 kendi efsanevi modülü hazır olduğunda açılır. S7 takvim adayı, ödül stoğu ve Kırılma Noktası’nın yeni rotalarının denge provası hazır. Güncel rotaların cihaz provası açık. [2.10.0 kabul provası](release-2.10.0-evidence.md) · [S1–S7 takvimi](season-rotation-and-mail.md) · [S7 ödül stoğu](season-7-art-manifest.md)

## Ödül ve takvim kuralları

- **Ortak parça eşdeğeri (OPE)** açık bir modüle uygulanır. Oyun yaygın/nadir/destansı/efsanevi için sırasıyla %100/%75/%35/%15 oranını ve mevcut yuvarlama kuralını kullanır. Örneğin 15 OPE efsanevi modül için 2 parça verir. Oyuncu onay ekranında gerçek modülü, parça miktarını ve simgesini görür. [Parça dönüşümü](../../server/app/arena_canon.py)
- Aşağıdaki tablolarda **Kredi** Devre Kredisi anlamına gelir. Bunlar paketin yeni veya yeniden tahsis ettiği ödüllerdir. 40 kademeli sezon yolunun temel kaynakları ve standart turnuva kaynak tabloları sezon bütçesine baz olarak alınır. Her başlık altında yeni kozmetiğin hangi kademe veya sıraya ayrıldığı yazılıdır. Haftalık turnuva kozmetiği ilgili sezonun **son haftasının** birincisine gider.
- Etkinlik tablosunda `veya` yazan ödüllerde tek seçim vardır. Her hak dönem, hesap ve eşik bazında sabit içerikle teslim edilir. Aynı maç, yenilenen istemci veya tekrar istek ikinci ödeme üretmez. Sezon sıralaması ve turnuva ödülleri Mesaj Kutusu’ndan, Takım İkmali ödülü Takım sayfasından alınır. Miktarlar ve kozmetik kimlikleri hak kazanıldığında dondurulur.
- Etkinlikler ardışık açılır ve aynı anda en fazla bir etkinlik penceresi işler. Haftalık turnuva ve dört haftalık takım turnuvası ayrı işler. Günün Koşusu, Kapı Savunması kartındaki günlük sıralamadır. S7’nin dördüncü haftası turnuva ve ödül teslimine ayrılır. S8–S12’nin dördüncü haftalarında son haftalık turnuvaya aşağıdaki etkinlik eşlik eder.
- Draft Arena için ayrı pilot kararı bekleyen ölçümler gerçek rakip sayısı, eşleşme beklemesi ve bağlantı kopmasıdır. Pilot uygun bulunursa kendi penceresi ve ödül bütçesi ayrıca belirlenir. [Draft Arena kapsamı](releases/2.9.0.md)
- Kozmetiklerde çerçeve avatarı kapatmadan dış kenarı kullanır. Profil zemini adı ve kupa bilgisini okunur bırakır. Takım seti arma, çerçeve ve isim renginden oluşur ve takım profiline bir kez açılır. Tüm eşyalar, modüller ve kaynaklar kart ve maç sonucunda kendi simgesiyle gösterilir. Üretimde TR/EN metin, 320 ve 393 piksel görünüm, sahiplik ve tekrar teslim kontrol edilir.

### Etkinlik takvimi · S7–S12

S12 öncesindeki tarihler 2027’ye, S12’nin Ocak pencereleri 2028’e aittir. Tüm başlangıç ve bitişler 03.00 TRT. Kalın satır içi adlar yeni etkinliklerin ilk açılışıdır. İptal veya erteleme halinde gerçekleşecek yeni tarih karttan güncellenir.

| Sürüm · Sezon | 1. hafta | 2. hafta | 3. hafta | 4. hafta |
| --- | --- | --- | --- | --- |
| 2.10.0 · S7 | 5–12 Temmuz · Akım Fırtınası | 12–19 Temmuz · Kırılma Noktası | 23–26 Temmuz · Takım İkmali | 26 Temmuz–2 Ağustos · Son haftalık turnuva ve ödül teslimi |
| 2.11.0 · S8 | 9–16 Ağustos · Ayna Devre | 16–23 Ağustos · Kapı Savunması ve Günün Koşusu | 23–30 Ağustos · Devre Seferi | 30 Ağustos–6 Eylül · **Sekiz Hamle** |
| 2.12.0 · S9 | 13–20 Eylül · Rastgele Deste | 20–27 Eylül · Kilit Denemesi | 27 Eylül–4 Ekim · Ayna Devre | 4–11 Ekim · Sekiz Hamle |
| 2.13.0 · S10 | 18–25 Ekim · Devre Seferi | 25 Ekim–1 Kasım · Payanda Denemesi | 5–8 Kasım · Takım İkmali | 8–15 Kasım · **Sinyal Hattı** |
| 2.14.0 · S11 | 22–29 Kasım · Akım Fırtınası | 29 Kasım–6 Aralık · Kapı Savunması ve Günün Koşusu | 6–13 Aralık · Kırılma Noktası | 13–20 Aralık · Sinyal Hattı |
| 2.15.0 · S12 | 27 Aralık–3 Ocak · Karşı Atış Denemesi | 3–10 Ocak · Ayna Devre | 10–17 Ocak · Devre Seferi | 17–24 Ocak · **Deste Bayrağı** |

### Etkinlik ödüllerinin kişi başı teorik tavanı

Seçimli ödüllerde her sütun kendi en yüksek olasılığını gösterir. Devre Seferi satırlarına planlanan ilk final hakkı, Günün Koşusu satırlarına yedi birincilik dahil. Sezon Yolu, turnuvalar ve standart maç ödülleri ayrı bütçelenir.

| Sezon | Kredi | Akı | OPE |
| --- | ---: | ---: | ---: |
| S7 | 345 | 37 | 10 |
| S8 | 1.355 | 20 | 33 |
| S9 | 335 | 29 | 23 |
| S10 | 185 | 11 | 22 |
| S11 | 1.610 | 56 | 20 |
| S12 | 180 | 8 | 39 |

## 2.10.0 · S7 · Kırılma Noktası ve Takım İkmali

Kırılma Noktası’nda oyuncu dış savunmayı yıktıktan sonra Kalkan Hattı ve Topçu Hattı arasında seçim yapar. Rota kartları karşılaşılacak modülleri ve uygun karşı hamleyi gösterir. Takım İkmali hafta sonu hedefinin geliştirme uygulaması hazır. Takım sayfası toplu hedefi, kişisel katkıyı ve kazanılan ödülü gösterir. Etkinlikten başlatılan ve çekirdek yıkımıyla tamamlanan PvE maçları katkı verir. Üç kişilik provada 3 + 3 + 2 katkı hedefi tamamlar. Maça girişteki takım kaydı ve eşiğe ulaşıldığındaki hak listesi sabitlenir. Takım değiştiren oyuncunun tek katkısı iki takıma yazılmaz. Pencere kapanınca yeni girişler durur. Önceden alınmış maçların sonucu ve hak edilen ödül işlenebilir. [Kırılma Noktası kabulü](release-2.10.0-evidence.md) · [Hafta sonu doğrulaması](../../server/tests/test_team_supply_weekend.py)

| Pencere veya kaynak | Koşul | Ödül |
| --- | --- | --- |
| 5–12 Temmuz · Akım Fırtınası | Günün ilk galibiyeti, en fazla yedi seçim | 45 Kredi **veya** 5 Akı |
| 12–19 Temmuz · Kırılma Noktası | Galibiyet, en fazla 75 sn ve en fazla 55 sn | Açık bir modüle sırasıyla 10, 18 ve 25 yaygın parça karşılığı. Dönem içinde iyileştirmede yalnız ödül farkı teslim edilir |
| 23–26 Temmuz · Takım İkmali | 8 ortak katkı, kişi başı en fazla 3, hak için en az 2 kişisel katkı | Uygun üyeye 30 Kredi ve 2 Akı |
| Sezon Yolu 20 / 40 | Her kademe bir kez | 20’de 100 Kredi. 40’ta **Bakır Perçin** oyuncu çifti |
| S7 kapanışı / son haftalık turnuva | İlgili birincilik | Sezon birincisine **Açık Geçit**, haftalık birinciye **İkmal Mührü** oyuncu çifti |

Kırılma Noktası’nda süre iki savaş hattının toplamıdır. Sunucu sayacı, dış savunmada başlayıp rakip çekirdeği yıkılınca durur. Rota seçiminde sayaç bekler. Kalkan ve Topçu hatlarında aynı eşikler geçerlidir. İlk ödülün modülü dönem boyunca kullanılır. Daha iyi bir sürede kazanılırsa yalnızca ulaşılan yeni kademeyle önceki ödeme arasındaki fark verilir.

**Ödül tasarımı.** Bakır Perçin’de mat lacivert panel ve bakır köşe perçinleri. Açık Geçit’te iki zırh kanadı arasından geçen tek ışık çizgisi. İkmal Mührü’nde yandan görülen iki yığılmış kasanın silueti. Üçü sırasıyla sezon ilerlemesini, sezon derecesini ve son hafta başarısını gösterir.

## 2.11.0 · S8 · İki ödül rotası ve çalan parça bildirimi

Devre Seferi’nin iki rotası mevcut karşılaşmalarla çalışır. İkmal Rotası eksik çekirdek CAN’ını en fazla 90 onarır. Atölye Rotası hazır destedeki Zırh’ı Bariyer ile değiştirir. Her ikisinin koşulu ve ödül simgesi seçimden önce görünür. İlk final hakkı seçilen rotaya bağlanır ve pencere sona erince de teslim edilebilir. Önceki seferden kazanılmış haklar korunur. Sezon 8’in üçüncü haftasındaki etkinlik yuvası 2.11.0 adayına bağlandı. [Rota ve ödül teslimi doğrulaması](../../server/tests/test_pve_expedition.py)

Sekiz Hamle’de herkes aynı seviye 1 destesiyle başlar. Rakip çekirdeğini 100 saniyede yıkmak için sekiz başarılı yerleştirme hakkı vardır. Sayaç rafın üstünde görünür. Altı ya da daha az yerleştirmeyle kazanılan ilk maç iki ödülü birlikte verebilir. Önce sekiz hamleyle kazanıp altı hamle ödülünü daha sonra almak da mümkündür. Sezon 8 penceresi 2.11.0 adayına bağlandı. Sezon 9 dönüşünde savunma düzeni değişir ve iki ödül için yeni hak açılır. [Savaş ve ödül sınırlarının doğrulaması](../../server/tests/test_eight_deployments.py)

| Pencere veya kaynak | Koşul | Ödül |
| --- | --- | --- |
| 9–16 Ağustos · Ayna Devre | İlk galibiyet, saldırı/savunma/taktik rollerinden bir seçim | Seçilen rolde açık bir modüle 15 OPE |
| 16–23 Ağustos · Kapı Savunması | Pencerede birer kez 10 imha / 60 sn / 90 sn | Sırasıyla 60 Kredi + 6 Akı / 45 Kredi + 4 Akı / 75 Kredi + 6 Akı |
| 16–23 Ağustos · Günün Koşusu | Günlük ilk üç, mevcut eşitlik kuralıyla | Sırasıyla 150 / 100 / 75 Kredi. Birinciye ayrıca Kapı Nöbetçisi rozeti |
| 23–30 Ağustos · Devre Seferi | İlk finalde tek rota hakkı | İkmal rotasında 40 Kredi **veya** Atölye rotasında açık bir modüle 10 OPE |
| 30 Ağustos–6 Eylül · Sekiz Hamle | İlk zafer / en fazla 6 yerleştirmeyle ilk zafer | 55 Kredi + 4 Akı / ayrıca 30 Kredi + 8 OPE |
| Sezon Yolu 20 / 40 | Her kademe bir kez | 20’de 10 Akı. 40’ta **Kırık Prizma** oyuncu çifti |
| S8 kapanışı / son haftalık turnuva | İlgili birincilik | Sezon birincisine **Gece Kalesi**, haftalık birinciye **İki Rota Damgası** oyuncu çifti |

**Ödül tasarımı.** Kırık Prizma’da üç asimetrik mor yüzey ve saten kenarlar. Gece Kalesi’nde uzaktan seçilen iki siper dişi ve camgöbeği kenar ışığı. İki Rota Damgası’nda Kredi rotası düz çizgi, atölye rotası dişli kol olarak okunur.

Takımlar Arası Turnuva birincisine Rota Birliği görünümü, ilk üç haftanın podyumlarına Lazer, Onarım ve Kalkan parçaları bağlandı. [2.11.0 yerel paket ve kapanış doğrulaması](releases/2.11.0.md)

### Ertelenen menü bestesi · Bakır Şafak

**Yön.** 100 BPM, 4/4, 50 ölçü ve 120 saniyelik döngü. Re minör piyano temasına bu düzenlemede obua yanıt verir. Marimba ve pizzicato yaylılar ilk ölçülerden itibaren hareket katar. Çerçeve davulu ve shaker ritmi destekler. Korno, yaylılar ve flüt ikinci yükselişi taşır. Son dört ölçü piyanoya döner.

**Uygulama ve kabul.** Parça mevcut menü listesine ve tekrar engeline bağlanır. Menüden deste hazırlığına geçişte faz sıçraması ve çift çalma kontrol edilir. Başlangıç miks hedefi yaklaşık −23 LUFS-I ve en çok −1 dBTP. 48 kHz/24 bit WAV kaynak ile OGG/AAC türevlerinde döngü dikişi, mono uyumu, arka plan dönüşü, sessiz mod ve fiziksel Android’de düşük ses kabulü alınır. [Mevcut müzik kabulü](release250-music-acceptance.md)

100 BPM taslağı dinleme arşivinde saklanıyor. Bakır Şafak ileri bir değerlendirmeye ertelendi ve 2.11.0 çalma listesi mevcut repertuvarla açılıyor. Parça değiştiğinde sağ üstte dört saniye boyunca “Şimdi çalıyor” kartı görünür. [Beste kaynağı](../../tools/compose_release211_music.py)

## 2.12.0 · S9 · Kilit Topu

Kilit Topu nişan alırken devrenin altındaki Kilit isabeti şeridinde üç kısalan çizgi, hedef hücrede kesik bir çerçeve görünür. Üç kısa mekanik tık nişanı, tok tek darbe atışı, kısa alçak klik iptali bildirir. İki yetenek adayı 1,1 saniye nişan ve 167 CAN sunar. İkisi de 76 ham hasar tavanını ve altı saniyelik dolumu korur. 100 ms aralıklarla EMP sınırı ve 154–167 CAN aralığında gövde dayanımı savaş motorunda doğrulandı. [Savaş motoru testleri](../../server/tests/game/test_lock_cannon.py)

Kilit Denemesi’nin Sezon 9 penceresi 20 Eylül 2027 saat 03.00 TRT’de açılır ve 27 Eylül saat 03.00 TRT’de kapanır. Hazır deste Kilit Topu, Lazer, Darbe Topu, Kalkan, Onarım ve Güçlendirici içerir. Ödül hakkı için bir kilit atışı rakibin CAN’ını gerçekten azaltmalı ve oyuncu rakip çekirdeğini yıkmalıdır. Başlamış maç kapanıştan sonra da ödülünü verebilir. Kayıt bir kez işlenir. [Takvim ve ödül testleri](../../server/tests/test_lock_trial_event.py)

Kilit Topu’nun ilk tasarımındaki koyu grafit gövde, bronz halka ve üç büyük çelik çene korundu. Darbe Topu, malzeme ve küçük ölçekte okunabilirlik için referans olarak kullanıldı. Ön ve yan yönler ana çizimden, sol arka yönler tamamlayıcı çizimden alındı. 16 kare, Darbe Topu ve Lazer ile aynı 384 × 384 piksel çözünürlükte ve devrenin ortak zemin çizgisine hizalı olarak paketlendi. Raf, profil ve ödül listesi devredeki ön üç çeyrek kareyi kullanır. Geri tepmede üst gövde hareket eder, kaide sabit kalır. Atış çıkışı seçili karenin ölçülmüş namlu noktasına bağlıdır. [Görsel boyut ilkesi](../SANAT_YONU_VE_GORSEL_YAYIN_KAPISI.md)

Normal atış kısa bir mekanik darbe ve mandal dönüşü kullanıyor. Nişan, kilit atışı ve iptal sesleri savaş miksinde öncelikli. Kilit atışı normal atıştan daha tok duyulur. Dört özgün ses için OGG ve AAC türevleri derlemeye bağlandı. PC önizlemesinde sesler kullanıcı tarafından kabul edildi. [Ses kaynağı](../../tools/generate_lock_cannon_audio.py)

17 Aralık 2026’da kullanıcı Kilit Topu’nu kabul etti. Kabul edilen PC önizlemesinde kaide ortak zemin çizgisine oturuyor, 384 × 384 piksel yön kareleri kullanılıyor ve nişan sayacı modül gövdesinin dışında görünüyor.

2.12.0 adayında kart, Sezon 8 kapanışı onaylanıp Sezon 9 açıldıktan sonra Arena 6’da 1.700 zirve kupayla ücretsiz ve seviye 1 olarak açılır. Devre Yolu ve koleksiyon aynı eşiği gösterir. Kart, kupa düşüşü ve sezon sonrasında hesapta kalır. Normal düelloda nişan sayacı görünür ve rakip nişanı ayrıca adlandırılır. Sezon 9’un dört etkinlik haftası, yedi ödül kaynağı ve dokuz yeni kozmetiği adaya bağlandı. [2.12.0 sürüm kaydı](releases/2.12.0.md) · [Kalıcı edinim testleri](../../server/tests/test_lock_cannon_acquisition.py)

<details>
<summary>Kilit Topu görselinin üretim komutu</summary>

Yerleşik ImageGen kullanıldı. [Ana çizim](../../native-assets/module-atlases/lock-cannon-turnaround.png) · [Sol arka çizim](../../native-assets/module-atlases/lock-cannon-rear-left.png) · [Birleştirilmiş atlas](../../native-assets/module-atlases/lock-cannon.png) · [Yön kayıtları](../../client/assets/ui/module-candidates-v1/lock_cannon-directions.json)

> Make a 4×4 alpha sprite TURNAROUND of EXISTING Lock Cannon from image 1, for the GRIDSHARD game board. This is an image-guided edit/continuation. Image 1 is the approved identity and must match: make it look as if we photographed exactly THAT model sixteen times on a turntable. Image 2 is only a style/readability benchmark for broad, clean painted bevels, not color or design reference. Preserve the original proportions, medium-height construct, oversized bronze ring completely visible on the front and side, large deeply recessed orange circular lens, precisely three chunky triangular silver jaws, short rugged graphite housing, angled silver side support, and the low dark-crimson stabilizer feet. Only the existing feet may be crimson. The dark graphite and silver body remains dominant. Keep the strong copper metallic highlight, substantial dark contours and saturated warm light. Retain the original heavy proportions and do not make a new tiny square red cannon, red shell, cartoon helmet, longer gun, or multiple barrels. In the rear views show the same housing with discrete dark fins, silver ribs and one or two restrained amber slits. The front and rear must be recognizable as the same device. Work at about the reference's slightly elevated game camera and keep that camera identical. Render in tactile clean hard-surface painted game art like the supplied original, with its original lighting and palette.
>
> 16 fully separate complete versions of the exact original machine, 4 rows × 4 columns, equal square grid cells, transparent alpha, 12% clear space on all edges. Lower-middle center for each, same screen scale and fixed foot baseline. Fixed orthographic camera. Rotate about the vertical ground axis by exactly 22.5° each frame, row-major. Row 1: east right side, 22.5° right/front, 45° right/front, 67.5° near front. Row 2: straight front, 112.5° near front-left, 135° left-front (this is closest to reference silhouette), 157.5° left-front. Row 3: west left side, 202.5° left-back, 225° left-back, 247.5° near rear. Row 4: true back, 292.5° near back-right, 315° back-right, 337.5° back-right. Genuine transparent background and all tiles separated. No labels, letters, grid, border, scene, shadow outside the object, drop shadow, text or UI.
>
> Create a matching correction strip of three adjacent transparent game sprites from Image 1, the existing GRIDSHARD Lock Cannon sheet. Keep the EXACT graphite armor, long bronze ring, red stabilizing foot, silver side rails, three front jaws and bright amber orange geometry, original camera and SHADING; preserve original identity. This is the rear-left missing side. Use the rear view in Image 1 as a model, rotate the same turret so the hidden front disk and bronze collar are ALL on the LEFT side of the image, with the dark rear exhaust grille and amber rear vent visible toward the RIGHT side of the image, in ALL THREE cells. These are NOT rear-right views. Do not show the orange front lens directly from these rear-quarter angles.
> Exactly three full sprites in one horizontal row on a transparent wide canvas, equal-width tiles, centered with 12% transparent safety gutters, no overlap, no text. First tile: closest to left profile, about 22.5° from left side toward rear (front/bronze remains on left; rear grille at right edge). Second: left rear 45° (front/bronze remains on left, rear grille at right now broader). Third: 67.5° from left side toward straight rear (front rim barely peeking at far left; rear grille nearly center-slight-right). One consistent orthographic elevated game camera, same upright pedestal, same size across all three cells, top-left light. No scenery, block divider, camera tilt, extra item, shadow outside sprite, or red repaint.

</details>

| Pencere veya kaynak | Koşul | Ödül |
| --- | --- | --- |
| 13–20 Eylül · Rastgele Deste | Günün ilk galibiyeti, en fazla yedi gün | 30 Kredi ve 3 Akı |
| 20–27 Eylül · Kilit Denemesi | Hazır desteyle en az bir kilit atışı CAN azaltır ve oyuncu kazanır, bir kez | 40 Kredi ve 4 Akı |
| 27 Eylül–4 Ekim · Ayna Devre | İlk galibiyet, bir rol seçimi | Seçilen rolde açık bir modüle 15 OPE |
| 4–11 Ekim · Sekiz Hamle | İlk zafer / en fazla 6 yerleştirmeyle ilk zafer | 55 Kredi + 4 Akı / ayrıca 30 Kredi + 8 OPE. S9’a ait yeni dönem hakkı |
| Sezon Yolu 20 / 40 | Her kademe bir kez | 20’de açık bir modüle 15 OPE. 40’ta **Nişan Halkası** oyuncu çifti |
| S9 kapanışı / son haftalık turnuva / takım turnuvası | İlgili birincilik | Sezon birincisine **Kızıl Mercek**, haftalık birinciye **Tek İsabet** oyuncu çifti ve şampiyon takıma **Kilit İttifakı** seti |

**Ödül tasarımı.** Nişan Halkası üstte açık olan üç işaret çizgisi kullanır. Kızıl Mercek’in cam dokusu koyu kenarlarda görünür. Tek İsabet küçük bir mekanik vurucu ve tek ışık noktasıyla okunur. Hazır deste Arena eşiğinden önce deneme erişimi verir. Kalıcı kartın ücretsiz edinimi Devre Yolu’nda görünür.

### Efsanevi saldırı · Kilit Topu / Lock Cannon

| Seviye 1 CAN | Akım | Normal atış | Ücretsiz kalıcı açılış |
| ---: | ---: | --- | --- |
| 155 | 4 | 27 hasar / 2,1 sn | S9 açıldıktan sonra Arena 6, 1.700 zirve kupa |

**İmza ve karşı oyun.** Yerleşimden veya son kilit denemesinin bitişinden 6 saniye sonra ilk uygun normal atış, mevcut hedefe **1,2 sn nişan** başlatır. Bu süre boyunca devrenin altındaki üç çizgi kısalır ve hedef hücrede kesik çerçeve görünür. Hedef geçerliyse normal atış yerine **76 ham hasarlı tek** atış yapılır. Kaynak EMP’ye girerse ya da hedef ölür veya Faz’a geçerse kilit iptal olur, yeni 6 saniyelik dolum başlar. Hedef değiştiğinde kilit taşınmaz. Dolmuş Akım veya destek bonusu hazırlığı kısaltmaz. Kalkan ve zırh mevcut isabet sırasıyla işlenir. Oyuncu görünen pencereye EMP, Faz veya kalkanla yanıt verebilir.

**Görsel ve ses.** Üç çeneli çelik namlu, açıkta bronz bir bilezik ve kırmızı denge ayağı. Nişanda kısa üç mekanik tık, atışta tek yalın metal darbesi duyulur. İptalde nişan göstergesi kapanır ve kısa bir klik duyulur. İmza yeteneğinde Hızlı Nişan süreyi 1,1 saniyeye indirir veya Takviyeli Gövde taban CAN’ı 167’ye çıkarır. İki dalın Kilit Atışı ham hasarı 76’dır.

## 2.13.0 · S10 · Darbe Payandası

| Pencere veya kaynak | Koşul | Ödül |
| --- | --- | --- |
| 18–25 Ekim · Devre Seferi | Koruma rotasında ilk final, bir seçenek | 45 Kredi **veya** açık bir modüle 12 OPE |
| 25 Ekim–1 Kasım · Payanda Denemesi | Hazır desteyle en az bir darbe dosta kurulan bağa aktarılır ve maç tamamlanır, bir kez | 45 Kredi ve 4 Akı |
| 5–8 Kasım · Takım İkmali | 8 ortak katkı, kişi başı en fazla 3, hak için en az 2 kişisel katkı | Uygun üyeye 30 Kredi ve 2 Akı |
| 8–15 Kasım · Sinyal Hattı | İlk 3/3 tamamlama / ilk 35 sn içinde tamamlama | 65 Kredi + 5 Akı / ayrıca 10 OPE |
| Sezon Yolu 20 / 40 | Her kademe bir kez | 20’de 120 Kredi. 40’ta **Çelik Bağ** oyuncu çifti |
| S10 kapanışı / son haftalık turnuva / takım turnuvası | İlgili birincilik | Sezon birincisine **Payanda Tacı**, haftalık birinciye **Siper Çizgisi** oyuncu çifti. Kazanan takıma **Bağlı Kalkanlar** takım seti |

**Ödül tasarımı.** Çelik Bağ’da çerçeveye iki noktadan tutunan açık mavi çelik kelepçe. Payanda Tacı’nda yükü taşıyan üç kiriş. Siper Çizgisi’nde kalın yatay zırh çıtası. Bağlı Kalkanlar’da arma iki halkalı, çerçeve tek kelepçeli, isim rengi açık arduvaz mavisi. Takım setini tek takım profili kullanır. İkmal kredisi ve Akı, hak kazanan üyenin hesabına ayrı gider.

### Efsanevi savunma · Darbe Payandası / Impact Brace

| Seviye 1 CAN | Akım | Saldırı | Ücretsiz kalıcı açılış |
| ---: | ---: | --- | --- |
| 310 | 4 | 0 | S10 açıldıktan sonra Arena 8, 2.650 zirve kupa |

**İmza ve karşı oyun.** Yerleşimden itibaren 9 saniyede bir, en düşük CAN oranındaki yaşayan çekirdek dışı dosta 3 saniyelik koruma bağı kurar. Eşitlikte mevcut örnek kimliği sırası kullanılır. Doğrudan bir rakip darbesinde hedefin zırh ve kalkan sonrası kaybının **%35’i**, pencere boyunca **en çok 60 CAN**, Payanda’nın kendi CAN’ına aktarılır. Fazla kısım normal hedefte kalır. Payanda aktarımda en az 1 CAN’da kalır, ardından bağ biter. Kendi üstüne, başka bir Payanda’ya veya çekirdeğe bağlanmaz. Aynı hedefte ilk geçerli bağ çalışır. Aynı kayıp bir kez kaydedilir, aktarılan bölüm yeni Akım, yansıma veya zincir tetiklemez. EMP, kaynak veya hedef kaybı bağı sonlandırır. Rakip görünür bağ sırasında Payanda’yı devre dışı bırakabilir veya üç saniyelik pencerenin bitmesini bekleyebilir.

**Görsel ve ses.** Alçak kobalt gövdede geniş açık çelik pahlar, iki kalın yay ve tek kablo makarası var. Bariyer ve Eşik Siperi, renk ve yüzey referansı olarak kullanıldı. On altı yön 384 × 384 pikselde ortak taban çizgisine oturuyor. Raf, hazır deste, profil ve ödül listesi aynı simgeyi kullanır. Bağ sırasında devrenin oluklarında mavi kablo, hedef hücrenin kenarında kelepçe ve kalan süre çizgisi görünür. Kelepçe kapanışı, aktarım darbesi ve bağ kopuşu için üç ayrı kısa ses vardır. [Görsel boyut ilkesi](../SANAT_YONU_VE_GORSEL_YAYIN_KAPISI.md)

**Yetenek dengesi.** Uzun Bağ pencereyi 3,3 saniyeye çıkarır. Takviyeli Gövde 310 olan taban CAN’ı 335’e çıkarır. Her iki seçenekte de %35 aktarım, 60 CAN tavanı ve 1 CAN tabanı geçerlidir. Testlerde 3 saniyeden sonra gelen darbeyi Uzun Bağ karşıladı. 315 CAN kaybettiren darbeyi Takviyeli Gövde ayakta tamamladı. [Savaş motoru testleri](../../server/tests/game/test_impact_brace.py)

**Payanda Denemesi.** Oyuncunun devresinde bir Bariyer hazır gelir. Ödünç destede Darbe Payandası, Lazer, Darbe Topu, Onarım, Kalkan ve Güçlendirici bulunur. Oyuncu bağla en az bir darbenin hasarını üstlenip maçı çekirdek yıkımıyla bitirdiğinde, galibiyet veya mağlubiyet sonucunda, 45 Kredi ve 4 Akı bir kez verilir. 25 Ekim 03.00–1 Kasım 03.00 Türkiye saati aralığında Sezon 10 açılışıyla katılıma açılır. Kapanıştan önce başlamış maçlar ödül alabilir. [Etkinlik ve ödül testleri](../../server/tests/test_brace_trial_event.py)

[2.13.0 sürüm ve doğrulama kaydı](releases/2.13.0.md)

## 2.14.0 · S11 · Kırılan Hat ve çift rota hedefi

| Pencere veya kaynak | Koşul | Ödül |
| --- | --- | --- |
| 22–29 Kasım · Akım Fırtınası | Günün ilk galibiyeti, en fazla yedi seçim | 45 Kredi **veya** 5 Akı |
| 29 Kasım–6 Aralık · Kapı Savunması | Pencerede birer kez 10 imha / 60 sn / 90 sn | Sırasıyla 60 Kredi + 6 Akı / 45 Kredi + 4 Akı / 75 Kredi + 6 Akı |
| 29 Kasım–6 Aralık · Günün Koşusu | Günlük ilk üç, mevcut eşitlik kuralıyla | Sırasıyla 150 / 100 / 75 Kredi. Birinciye ayrıca Kapı Nöbetçisi rozeti |
| 6–13 Aralık · Kırılma Noktası | Süre kademeleri ve iki farklı rotada zafer | Galibiyet, 75 sn ve 55 sn kademeleri sürer. İki rota tamamlanınca bir kez **İki Hat** profil rozeti |
| 13–20 Aralık · Sinyal Hattı | İlk 3/3 tamamlama / ilk 35 sn içinde tamamlama | 65 Kredi + 5 Akı / ayrıca 10 OPE. S11’e ait yeni dönem hakkı |
| Sezon Yolu 20 / 40 | Her kademe bir kez | 20’de 12 Akı. 40’ta **Rezonans Halkası** oyuncu çifti |
| S11 kapanışı / son haftalık turnuva | İlgili birincilik | Sezon birincisine **Titreşim Tacı**, haftalık birinciye **Son Vuruş** oyuncu çifti |

**Ödül tasarımı.** İki Hat rozeti iki yatay hat ve aradaki tek açıklıktan oluşur. Rezonans Halkası’nda halka üzerinde okunur statik çentikler. Titreşim Tacı’nda gümüş ve menekşe renkte iki çatallı profil. Son Vuruş’ta merkezden dışa açılan tek darbe izi. Hızlı parlamalar yerine biçim ve kontur kullanılır.

### Yeni savaş bestesi · Kırılan Hat

**Yön.** 128 BPM, 4/4, aynı 32 ölçü ve 60 saniyelik çevrime oturan katmanlar. Düşük sentetik nabız ve kısa metal vurmalılar tabanı kurar. Normal savaşta palm-muted gitar ve seyrek bas yürüyüşü girer. Devre Gerilimi yükselirken senkoplu üst vurmalılar ve daha sık gitar vurguları eklenir. Kritik çekirdekte ritmin altı bir an çekilir ve ince, düzenli bir üst katman duyulur. Çekirdek ikazı, EMP ve modül birleşme efektleri için orta/üst frekansta yer ayrılır.

**Uygulama ve kabul.** Aynı fazda çalışan bas, nabız, vurmalı, gitar ve kritik katmanları ayrı WAV olarak teslim edilir, OGG/AAC türevleri hazırlanır. Menü, maç başlangıcı, normal savaş, baskı, kritik çekirdek ve sonuç geçişleri mevcut ses durumlarına bağlanır. İlk miks hedefi normal yatakta yaklaşık −20 LUFS-I, savaş ve efekt birlikte en çok −1 dBTP. Arka plan dönüşü, sonuç müziğiyle çakışma, uzun maç döngüsü, düşük ses seviyesi ve gerçek Android hoparlör/kulaklık kabul edilir. [Mevcut ses geçişleri](../../client/src/gridshard-audio.js) · [Savaş sesi kabulü](release-240-core-audio-matrix.md)

## 2.15.0 · S12 · Karşı Atış Topu

| Pencere veya kaynak | Koşul | Ödül |
| --- | --- | --- |
| 27 Aralık 2027–3 Ocak 2028 · Karşı Atış Denemesi | Hazır desteyle en az bir karşı atış yapılır ve maç tamamlanır, bir kez | 50 Kredi ve 4 Akı |
| 3–10 Ocak 2028 · Ayna Devre | İlk galibiyet, bir rol seçimi | Seçilen rolde açık bir modüle 15 OPE |
| 10–17 Ocak 2028 · Devre Seferi | İlk finalde tek rota hakkı | İkmal rotasında 45 Kredi **veya** Atölye rotasında açık bir modüle 12 OPE |
| 17–24 Ocak 2028 · Deste Bayrağı | Tamamlanan bir koşuda ilk etap zaferi / aynı koşuda iki etap zaferi | 40 Kredi + 4 Akı / ayrıca 45 Kredi + 12 OPE |
| Sezon Yolu 20 / 40 | Her kademe bir kez | 20’de açık bir modüle 15 OPE. 40’ta **Ters Akım** oyuncu çifti |
| S12 kapanışı / son haftalık turnuva | İlgili birincilik | Sezon birincisine **Karşı Darbe**, haftalık birinciye **Kış Atölyesi** oyuncu çifti |

**Ödül tasarımı.** Ters Akım’da ters yönlü iki kanal çizgisi ve buz mavisi kenar. Karşı Darbe’de kavisli kızıl piston ve fildişi vurgu. Kış Atölyesi’nde buzlu çelik, tek amber fener ve geniş koyu yazı alanı. Ücretsiz denemede kartın kendi atış ve dolum ikonları kullanılır.

### Efsanevi saldırı · Karşı Atış Topu / Countershot Cannon

| Seviye 1 CAN | Akım | Normal atış | Ücretsiz kalıcı açılış |
| ---: | ---: | --- | --- |
| 190 | 4 | 29 hasar / 2,4 sn | S12 açıldıktan sonra Arena 9, 3.150 zirve kupa |

**İmza ve karşı oyun.** CAN azaltan ilk doğrudan rakip isabeti 4 saniyelik sayaç başlatır. Pencere içinde üç ayrı geçerli isabet alırsa 4 saniyeliğine karşı atış hazır olur. Sıradaki normal atış mevcut hedef sırasındaki geçerli hedefe **58 ham hasar** verir ve yükü harcar. Ardından 7 saniye boyunca yeni yük toplanmaz. Tamamen emilen isabet, yansıma, süreli hasar, dost hasarı ve aynı atışın ikincil etkileri sayaç doldurmaz. Hazır yük süresi dolarsa ya da EMP ile kesilirse silinir. Hücrede dolan üç gösterge ve hazır olunca açılan piston karşı hamle penceresini gösterir. Rakip hızlı tekil atışlarla yükü beslemek yerine ağır vuruş, kısa bekleme veya EMP seçebilir.

**Görsel ve ses.** Alçak iki kızaklı namlu ve gövdede gözle ayrılan üç bakır yük göstergesi. Her yük için kısa, farklı perdede mekanik klik. Hazır olunca mat bir mandal sesi, atışta kısa sıkışmış hava ve metal vurgu. İlk yetenek denemesi hazır yükü 0,5 sn uzatan ve gövde CAN’ını artıran iki dala bakar. Yük adedi ve 7 saniye ara korunur.

## Üretim ve yayın kabulü

1. **2.10.0 önce.** Takım İkmali ve Kırılma Noktası’nın cihaz kabulü, yeni modülsüz sezon açılışının sınır testleri ve S6 ödül tesliminden S7’ye geçiş provası. Sonra sırayla 2.11.0–2.15.0 işlenir.
2. **Üç efsanevi modül.** İmza, seviye 1’de yetenek yatırımı olmadan çalışır. Her modül için özgün 16 yönlü, şeffaf 4×4 atlas, ortak kart/savaş/sonuç görseli ve ayrı kısa efekt sesleri üretilir. Sabit kamera, ortak taban çizgisi ve yaklaşık 40 pikselde ayırt edilen gövde hedeflenir. Yetenek prototipleri kabulden sonra mevcut dört kademe şemasına işlenir. [Modül tasarım ilkeleri](../NIHAI_MODUL_ENDERLIK_YETENEK_V7_20261101.md) · [Atlas ve karşı oyun örneği](card-06-release.md)
3. **Denge ve ücretsiz edinim.** Eşit seviyeli karşılaştırmada hızlı, ağır ve savunma desteleriyle karşı oyun denenir. Başlangıç, azami seviye, EMP, Faz, kalkan ve aynı adımda birden fazla isabet sınanır. Sezon açılış saniyesi, arena eşiğinden bir kupa aşağısı, tam eşik ve sezon sonrasındaki kalıcı sahiplik için test gerekir. Üç kart seviye 1’de ücretsiz ve kalıcı açılır. Etkinliklerdeki hazır desteler deneme erişimi sağlar.
4. **Ödül ve yayın.** Dönem, kademe ve sıra başına kaynak bütçesi simüle edilir. Aynı hafta oynanabilen etkinlik, Günün Koşusu, sezon yolu ve turnuva tavanları birlikte hesaplanır. Hak kazanma, çevrimdışı kapanış, kapanış sonrası teslim, tekrar istek ve takım değişimi test edilir. Sürüm için desteklenen önceki istemci uyumu, CI, geri yükleme provası, fiziksel Android ve imzalı AAB kabulü alınır. Sürüm notu ile sezon açılış duyurusu ayrı yayınlanır. [Yayın akışı](../MOBILE_RELEASE_RUNBOOK.md)
