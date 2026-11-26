# 2.6.0 katkı ve ustalık ödül bütçesi

26 Kasım 2026 · REWARD-04 tasarım kararı. Tutarlar S3 pilotu içindir. Yayın ve hak üretimi RELEASE-03 kabulüne bağlıdır.

Sıralama, turnuvanın kupa, rozet ve kozmetik ödüllerini belirlemeye devam eder. Katkı ve ustalık hedeflerine sıralamadaki yeri ne olursa olsun uygun oyuncular erişebilir. S3 Devre Deneyi pilotunda yedi sabit problemin her biri ilk çözümde kaynak verir. Turnuva katkısı için ayrı bir bütçe ve etkinleştirme kararı vardır.

| Kaynak | Hedef | Devre Kredisi | Akı | Hesap başına üst sınır |
| --- | --- | ---: | ---: | --- |
| Devre Deneyi | Günün problemini sunucuda ilk kez çöz | 20 | 2 | Problem başına 1 hak. Yedi problemde toplam 140 kredi ve 14 Akı. |
| Devre Deneyi tekrarı | Kendi çözümünü veya kişisel süreni geliştir | 0 | 0 | Keşif Günlüğü ilk başarıyı ve en iyi süreyi tutar. |
| Turnuva katkısı | Bir haftada farklı iki rakibe karşı iki uygun maçı bitir | 40 | 4 | Haftada hesap başına 1 ortak hak. Dört haftada toplam 160 kredi ve 16 Akı. |

Deney pilotunun toplam tavanı, katılabilecek `N` hesap için `140 × N` Devre Kredisi ve `14 × N` Akı. Turnuva katkısı ayrıca onaylanırsa dört haftalık toplam tavan hesap başına 300 kredi ve 30 Akı olur. Örneğin 100 hesabın iki kaynağı tamamen tüketmesi 30.000 kredi ve 3.000 Akı eder. Bir Deney ödülü, 2.5 ücretsiz ekonomi planındaki en düşük günlük emirle benzer kredi verir ve onun Akı tutarının %14’ünden azını kullanır. Yedi ilk başarının toplamı, tek bir haftalık garantili modül parçası teklifinin 500 kredilik fiyatının %28’idir. Kupa, sezon deneyimi, modül parçası, sandık veya kozmetik bu bütçeye eklenmez. Kaynaklar ücretsiz oyun içi para birimleridir.

## Devre Deneyi koşulları

- Sunucu, başlatma anında hesap, UTC günü, problem kimliği, kural revizyonu, sabit tohum ve desteyi oturuma bağlar. Sonuç, sabit düzende çalışan savaş motorunun olaylarından doğrulanır. İstemciden gelen başarı, harcanan Akım veya süre beyanı hak üretmez.
- İlk başarı kimliği `hesap + Devre Deneyi + UTC gün + problem kimliği` olur. Oturum ve kural revizyonu doğrulama kaydına yazılır. Aynı gün içinde kural düzeltmek ikinci ödülü açmaz. Hak ve içerik görüntüsü tek kalıcı işlemde saklanır. Tekrar gönderim mevcut makbuzu döndürür.
- Her yeni UTC gününde yeni problem başlatılır. Bir önceki gün açılmış ve sunucuda henüz süresi dolmamış oturum, sabitlenmiş problem ve ödülüyle tamamlanabilir. Örneğin 00.00 UTC öncesinde açılan oturum ödülü önceki güne yazar. Süresi dolan, iptal edilen veya terk edilen oturum ödül üretmez. Çevrimdışı dönüş aynı oturumu kullanır.
- Yedi problem farklı çözüm hedeflerine ve benzersiz kimliklere sahip olur. Pilot bitince geçmiş Keşif Günlüğü ve kazanılmış haklar erişilebilir kalır. Yeni haklar için ayrı problem stoğu ve bütçe onaylanır.

## Turnuva katkısı koşulları

- Yalnız sunucuda kayıtlı turnuva maçında iki gerçek ve uygun hesabın normal sonuçla tamamladığı maç sayılır. Her iki tarafta en az iki kabul edilmiş modül yerleştirmesi ve karşı rakibe en az bir doğrulanmış hasar olayı aranır. Galibiyet ve mağlubiyet aynı katkıyı sağlar. Beraberlik, maç normal olarak tamamlanmışsa geçerlidir.
- Arena AI, eğitim, arkadaş maçı, Devre Deneyi, bot takımı maçları, teslim, boşta kalma nedeniyle hükmen bitiş, süre aşımıyla iptal ve yönetici test hesapları kapsam dışındadır. Yeniden bağlanıp normal tamamlanan maç uygun kalır. Devre Deneyi’nin sabit AI düzeni kendi ilk başarı kapsamında değerlendirilir.
- Haftalık ve takım turnuvalarında aynı rakip hesabı o hafta yalnız bir kez sayılır. Aynı maçın birden fazla kanala yazılması veya sonucu tekrar oynatması katkı artırmaz. Eşsiz rakip ve işlenmiş maç kimliği sunucuda hesap ve tahakkuk haftasıyla birlikte kaydedilir. Takım değiştirmek ve kayıt yenilemek hakkı sıfırlamaz.
- Ortak hak kimliği `hesap + turnuva katkısı + UTC hafta` olur. Maçın sunucuda sabitlenmiş turnuva haftası esas alınır. Kapanış sırasında tamamlanmış bekleyen sonuçlar mevcut sonuç kuyruğundan işlenir. Eşiğe ulaşan, sıralama ödülü de kazanmış olabilir. Mevcut takım turnuvası katkı puanı ve sıralama ödülleri kendi kurallarıyla işler.
- S3 pilotunda bu kanal ayrı onay bekler. Önce kişiye özel yeni hak üretmeden uygun maç, farklı rakip, teslim ve beklenen ödül toplamı ölçülür. Ödül açılmadan önce bütçe ve maç bulunabilirliği yeniden değerlendirilir.

## Sunucu prototipi için kabul

| Durum | Beklenen |
| --- | --- |
| Geçerli ilk çözüm | Bir 20 kredi ve 2 Akı hakkı. |
| Aynı probleme tekrar veya eşzamanlı ilk çözüm | Bir hak ve aynı ilk başarı kaydı. Geçerli tekrar kişisel süreyi iyileştirebilir. |
| Gün sınırını geçen açık oturum | Süresi dolmadıysa başladığı günün sabit ödülü. Yeni günün hakkı bağımsız. |
| Kural revizyonu, servis yeniden başlatma veya ödül talebi tekrarı | Mevcut hak veya makbuz korunur. Yeni kaynak oluşmaz. |
| Stok bitti ya da hak üretimi durduruldu | Yeni hak kapalı. Kazanılmış haklar ve geçmiş günlük erişilebilir. |
| Aynı rakibe tekrar, aynı maçın ikinci kaydı veya hükmen sonuç | Ek katkı yok. |
| İki geçerli karşılaşmada farklı rakip, derecesi ne olursa olsun | Katkı kanalı onaylıysa ortak haftalık hak bir kez doğar. |

## İlk deneyin sunucu prototipi

Kalkan problemi sunucuda sabit bir deste ve yerleşim tohumu ile başlar. Oyuncu 12 saniye içinde bir açılış kartı seçer. Motor, hedefin geçici kalkanından Kalkan Kırıcı ile parça koparılıp aynı atışta hedefin CAN’ına hasar verildiğini doğrular. Makbuz ve 20 kredi ile 2 Akı aynı profil işleminde saklanır. Tekrar, en iyi süreyi günceller. `daily_challenge` duraklatma kaynağı yeni oturum açılışını durdurur ve başlamış oturumun zamanında bitmesine izin verir.

Prototip geliştirme ortamında açıkça etkinleştirilir. Yedi problem, S3 yayın profili ve Etkinlikler arayüzü sonraki kabul adımlarıdır. [Sunucu oturumu](../../server/app/daily_challenge.py) · [Kural](../../server/app/challenge_rules.py) · [HTTP ve kalıcılık testleri](../../server/tests/test_daily_challenge.py)

Ekonomi karşılaştırması S2’nin mevcut ödül tanımlarına, maç uygunluğu mevcut savaş sonuçlarına dayanır. [Ücretsiz ekonomi tanımı](free-economy-250-v1.json) · [Mağaza teklifleri](../../server/data/shop_offers_v1.json) · [Takım turnuvası](../../server/app/team_tournament.py) · [Oyun ilerlemesi](../../server/app/player_progression.py)
