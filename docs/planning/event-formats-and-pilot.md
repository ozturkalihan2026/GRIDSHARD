# GRIDSHARD etkinlik tasarımları

28 Kasım 2026 · 2.6.0 ve sonraki içerik paketlerinin etkinlik planı

## Benzer oyunlarda işe yarayan mekanikler

- **Clash Royale Draft Challenge** rakibe bırakılacak kartı da seçim konusu yapıyor. Bilinmeyen desteyle oynama, her maçta farklı açılış ve karşı oyun gerektiriyor. GRIDSHARD’da ilk pilot, giriş hızını korumak için altılı desteyi sunucudan hazır verir. İleriki bir Draft Arenası oyuncuya seçim hakkı ekleyebilir. [Supercell](https://supercell.com/en/games/clashroyale/blog/news/what-is-draft-challenge/)
- **Marvel Snap High Voltage: Overdrive** hızlandırılmış oyuna rastgele kart ekleyerek aynı kombinasyonların tekrarlanmasını azaltmayı hedefliyor. Kupa kaybı olmadan oynanıyor ve galibiyet ilerleme sağlıyor. GRIDSHARD’da eşit seviyeler ve ücretsiz tekrar, alışılmadık destelerle risk almayı kolaylaştırır. [Second Dinner](https://marvelsnap.com/high-voltage-overdrive/)
- **Hearthstone Tavern Brawl** ilk galibiyet için bir paket veren ücretsiz etkinlik kullandı. GRIDSHARD ilk galibiyette mevcut kaynaklardan sabit bir ödül verir. Oyuncu, kazanmadan önce ödülün içeriğini görür. [Blizzard](https://hearthstone.blizzard.com/en-us/news/24316976/an-early-look-at-patch-372-battlegrounds-season-15-2v2-tavern-brawl-and-more)
- **Legends of Runeterra Path of Champions** karşılaşmaları ilerleyen bir rotaya bağlıyor ve tamamlanan seferlere özgü ödüller veriyor. GRIDSHARD’da bu yapı PvE Seferi’nde farklı açılışlar, rota seçimi ve final karşılaşması için kullanılabilir. [Riot Games](https://support.riotgames.com/en-us/legends-of-runeterra/gameplay/guide-to-the-path-of-champions)

## 2.6.0 pilotu · Rastgele Deste

- 8 Şubat 2027 03.00 TRT’de açılması, 15 Şubat 03.00’te yeni maç alımını bitirmesi planlanır. Sezon 5’in üçüncü haftasında tekrar açılır. Başlayan maç, başladığı UTC gününün ödül hakkıyla tamamlanır. [Haftalık takvim](season-rotation-and-mail.md)
- Sunucu her maç için oyuncuya ve Dengeli AI rakibine altışar kart dağıtır. Her destede iki saldırı, iki savunma ve iki taktik modülü vardır. Modüller eşit seviyede çalışır. Ödül koşulu, tam savaşta rakibin çekirdeğini yıkmaktır.
- Günün ilk galibiyeti **20 Devre Kredisi ve 2 Akı** verir. Yedi günde hesap başına tavan **140 Devre Kredisi ve 14 Akı**. Yeniden giriş ücretsizdir. Galibiyet ödülü hesaba ve maçın UTC gününe bağlıdır. Ödül makbuzu maç sonucunda görünür. Kupa, sezon XP’si ve deste sahipliği bu etkinliğin dışında kalır.
- Etkinlik kartı hedefi ve ödülü gösterir. Tek dokunuşla mevcut savaş ekranına geçilir. Ödülsüz deste denemesi oyuncunun kayıtlı destesiyle ayrı düğmeden açılır. Kalkan Açığı ve tek hamlelik deney vitrini 2.6.0 üretim kapsamından çıkarıldı.
- Pilot kabulünde ilk maç başlatma, ilk ve tekrar galibiyet, yenilgi, gün değişimi, ödül kaydı ve normal arenaya dönüş ölçülür. 320 ve 393 px’de altı kartın görünmesi, mobilde gerçek CAN kaybı ve sezon öncesi gizlilik sınanır. İlk pilotun tamamlanma oranı, maç süresi ve ertesi gün tekrar oynama oranı sonraki planı belirler.

## Sürümlere dağılım

2.6.0’dan itibaren her içerik paketine bir ilk kez oynanacak etkinlik atanır. Pilot haftaları ilgili sezonun açılışına bağlıdır. Açılış ve kapanış saatleri 03.00 Türkiye saati olarak planlanır. [Etkinlik pencereleri ve sürüm takvimi](../GRIDSHARD_ODUL_PORTFOYU_VE_SURUM_TAKVIMI_20261103.md)

| Paket | Yeni etkinlik | Oyuncunun kararı ve gerilim | Ödül ve ilk kabul |
| --- | --- | --- | --- |
| **2.6.0** | **Rastgele Deste** | Sunucudan gelen dengeli altılıyla gerçek maçta rakip çekirdeğini yık. | Günün ilk galibiyetine 20 Devre Kredisi ve 2 Akı. |
| **2.7.0** | **Devre Seferi** | Üç duraklı PvE. Deste takviyesi ile çekirdek onarımı arasında seçim yap ve finalde seçimin sonucunu gör. | İlk final zaferinde hedefli modül parçası seçimi. Bölüm arası kayıt, iki rotanın dengesi ve tek ödül teslimi sınanır. |
| **2.8.0** | **Akım Fırtınası** | İki tarafa aynı anda görsel uyarı gelir. Akım yükselişinde baskı kur veya karşı hamle için Akım tut. | İlk galibiyette Devre Kredisi veya Akı seçimi. Uyarı okunurluğu, maç süresi ve yüksek maliyetli kartların kazanma oranı ölçülür. |
| **2.9.0** | **Ayna Devre** | İki taraf aynı altı modülle başlar. Rakibin açılışına aynı kartlarla farklı bir karşılık ver. İlk pilot Dengeli AI karşısında oynanır. | İlk galibiyette seçilen role bağlı modül parçaları. Taraf ve açılış adaleti, maç süresi ve tekrar oynanma ölçülür. |
| **Sonraki içerik paketi** | **Kırılma Noktası** | Savunma hattı iki aşamada açılır. İlk hattı erken yıkıp ikinci dalgaya düşük Akımla gir veya hazırlık yapıp iki dalgayı da karşıla. | İlk temizlemede etkinliğe özgü arma veya seçili kaynak. İki saldırı penceresi ve rakibin niyeti telefonda okunmalıdır. Sürüm numarası ve tarih takvim kararıyla atanır. |

Draft Arenası, gerçek oyuncu sayısı, eşleşme süresi ve bağlantı kalitesine bağlı ayrı bir pilot kararı olarak izlenir. Ayna Devre’nin AI pilotu kendi kabul koşullarına sahiptir.

S7 ve S8 için örnek oyunların etkinlik takvimleri, ödül türleri ve GRIDSHARD’a önerilen pilot sırası planlandı. [2.9.0 sonrası etkinlik ve ödül planı](post-290-liveops-plan.md)

Kapı Savunması ve 2’ye 2 Ortak Devre adaylarının kuralları, sıralaması, ödülleri ve prototip sırası ayrı planda yer alır. [Savaş ekranında oynanan etkinlikler](battle-screen-events.md)

## 2.8.0 yerel deneme · Akım Fırtınası

Fırtına savaşın 30. ve 70. saniyelerinde başlar. Her dalga 10 saniye sürer ve beş saniye önce uyarı görünür. İki taraf da dalganın başında ve beşinci saniyesinde birer ek Akım alır. Akım sınırı ve normal üretim sayacı korunur. İkinci dalgadan sonra maç normal Akım üretimiyle devam eder. Oyuncu dalgada ağır modül basmak için alan açabilir veya gelen baskıya karşı Akım saklayabilir.

Etkinlik, mevcut savaş ekranını ve Dengeli AI'yı kullanır. Sezon 5'in ilk haftası 19–26 Nisan 2027, dönüşü Sezon 7'nin ilk haftası. Günün ilk uygun galibiyetinde 30 Devre Kredisi veya 3 Akı seçilir. Ücretsiz maçın ödül günü, sunucunun maçı açtığı UTC günüdür. Hak, pencere kapanınca da alınabilir ve aynı seçenek tekrar istendiğinde aynı makbuz döner. Yedi günlük azami bireysel ödül 210 Devre Kredisi veya 21 Akı. Yerel deneme hesap ödülü vermez. [Sunucu kuralı](../../server/app/game/current_storm.py) · [Savaş ekranı provası](../../e2e/current-storm.spec.js) · [Haftalık takvim](season-rotation-and-mail.md)

29 Kasım yerel kabulünde gerçek maç başladı, altı kart gösterildi ve kartlar sahaya kondu. 320 × 568 Türkçe görünümde ön uyarı, 393 × 852 İngilizce görünümde etkin pencere ve ardından normal süre sayacı doğrulandı. Sunucu testleri iki tarafın aynı anda bonus aldığını, normal Akım sayacının korunduğunu ve 12 Akım sınırının aşılmadığını doğruladı.

## Ortak yayın kabulü

- Kapsam kapanışında hedef, kural, ücretsiz katılım, takvim, ödül bütçesi ve tek teslim koşulu belirlenir. Kaynak miktarları ve özgün kozmetik stoğu pilot kabulünde kesinleşir.
- Etkinlik mevcut modül çizimlerini, altın etkinlik başlıklarını ve GRIDSHARD savaş efektlerini kullanır. 320 ve 393 px TR/EN, normal savaş davranışı ve gerçek cihazda kural okunurluğu kontrol edilir.
- Etkinlik sunucu tarafından zamanlanır. Sezon geçişi Sistem mesajına etkinlik tarihi ve kesinleşmiş ödülü eklenir. Etkinlik kapanışında yeni giriş durur. Başlamış maç veya koşunun ödül hakkı korunur.
- Yayın kararı ilk maç başlatma, tamamlama, maç süresi, tekrar oynama ve ödül maliyetini değerlendirir. Etkinliğin zorunlu kapsamı yetişmediğinde sürüm tarihi veya uygulanabilir etkinlik kapsamı yeniden planlanır.
