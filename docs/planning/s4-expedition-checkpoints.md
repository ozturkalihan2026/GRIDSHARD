# Devre Seferi · S4 sunucu prototipi

28 Kasım 2026 · 2.7.0 geliştirme kaydı

| Durak | Rakip düzeni | Oyuncunun kararı |
| --- | --- | --- |
| Dış Hat | Önde Kalkan ve savunma ağırlıklı AI | İlk saldırıyı kalkanı açmak için kullan veya uzun savaşa hazırlan. |
| Baskı Hattı | Başlangıçta Seri Top ve saldırı ağırlıklı AI | Önceki çekirdek CAN’ını taşı. Başlamadan onarım veya deste takviyesi seç. |
| Ana Kasa | Koruyucu Kubbe ve Ray Topu ile kontrol ağırlıklı AI | Savunma ve ağır atış arasında öncelik belirle. Bu galibiyet bonus yolunu açar. |
| Röle İkmali | Ark Topu ve Yansıtıcı ile bonus karşılaşma | İlk atışlar arasında devreyi kur. Ayrı ilk tamamlama kaydı oluşur. |

Onarım çekirdeğe en fazla 90 CAN ekler. Deste takviyesi altılı destedeki Zırhı Bariyerle değiştirir. Durak galibiyetinden kalan çekirdek CAN’ı sonraki savaşa taşınır. Yenilgide son tamamlanan duraktaki kayıt üzerinden tekrar oynanır.

Profil kaydı koşu kimliğini, içerik sürümünü, seçilen yolu, son tamamlanan durağı ve açık maç kimliğini taşır. Sunucu, beklenen maç kimliği ve gerçek motor sonucu uyuştuğunda ilerlemeyi işler. Aynı sonuç tekrar işlendiğinde ilerleme bir kez kaydedilir. Final ve bonus rota ilk bitirişleri ayrı kimlikle tutulur.

İlk kabulde dört karşılaşmanın başlangıç düzeni, iki rota seçimi, her durak sonrasında profilden yükleme, kesinti sonrası aynı duraktan tekrar giriş ve başarısız yazımın kurtarılması sınandı. [Sunucu prototipi](../../server/app/pve_expedition.py) · [Kalıcılık testleri](../../server/tests/test_pve_expedition.py)

## Etkinlikten savaşa giriş

Etkinlikler kartı üç ana durağı, bonus rotayı ve taşınan çekirdek CAN’ını gösterir. Oyuncu koşuyu başlattıktan sonra sıradaki karşılaşmaya girer. Geri dönüşte açık maç kimliği kullanılır. O maç kapandıysa son durak kaydından tekrar girilir. Sonuç ekranındaki Devam düğmesi oyuncuyu sefer kartına götürür. Kart, ilk galibiyetten sonra gerçek onarım miktarını ve Bariyer takviyesini gösterir.

Giriş sunucu takvimine ve S4 yayın kaydına bağlıdır. Pilot kapanışı veya duraklatma yeni koşuları kapatır. Başlamış koşu kaldığı duraktan devam edebilir. İmzalı oturum yalnız kendi profilinin koşusunu oynatabilir. Maç sonucu veritabanına yazılırken kesinti olursa bekleyen gerçek sonuçtan aynı durak kaydı bir kez kurtarılır.

320 px Türkçe ve 393 px İngilizce mobil tarayıcı provası ilk savaşa girişi, sayfa yenilendikten sonra aynı maç kimliğini, kayıtlı durak ilerlemesini ve Bariyer’in ikinci maç destesine girmesini kapsar. Prova, sonuç akışını sınamak için rakip çekirdeğini yalnız yerel test sunucusunda bitirir. Fiziksel cihazda oynanabilirlik ve iki yolun denge kabulü açıktır. [Tarayıcı provası](../../e2e/pve-expedition.spec.js) · [PostgreSQL işlemleri](../../server/tests/test_postgres_persistent_operations.py)

## Ödül hakları

| Kazanım | Ödül | Teslim sınırı |
| --- | --- | --- |
| İlk Ana Kasa zaferi | Oyuncunun açtığı kartlar arasından üç hedef. Oyuncu bir hedef seçer. Yaygın, nadir, epik ve efsanevi kart miktarları sırasıyla 20, 10, 4 ve 2 parça. | Hesap başına bir seçim. |
| İkinci Ana Kasa zaferi | 20 Devre Kredisi | Hesap başına bir tekrar ödülü. |
| İlk Röle İkmali zaferi | 40 Devre Kredisi | Hesap başına bir yan rota ödülü. |

Ana Kasa seçimi oluşturulurken açık kartlar içinden oyuncunun kayıtlı destesindekiler öne alınır. Üç hedef ve miktar kazanım anında sabitlenir. Etkinlikler kartında oyuncu hedefi seçip onaylar. Tekrar ve yan rota ödülleri ayrı düğmelerden alınır. Kazanılmış hak, pilot penceresinin sonunda ve yeni koşuya geçildiğinde korunur. Seçim, parça veya kredi bakiyesiyle aynı işlemde kaydedilir. Aynı teslim tekrar istenirse kayıtlı makbuz döner.

Yerel PostgreSQL provasında ödül yazımı kesildiğinde parça bakiyesi ve teslim kaydı geri alındı. Pilot kapanışından sonra yeniden deneme ödülü verdi. Profil önbelleği temizlendikten sonra aynı istek kayıtlı makbuzu döndürdü. Mobil Chrome provasında ilk final seçimi ve bonus kredi teslimi oyun içinden tamamlandı. [PostgreSQL provası](../../server/tests/test_postgres_persistent_operations.py) · [Mobil tarayıcı provası](../../e2e/pve-expedition.spec.js)

## Rota dengesi provası

İlk kural sürümünde on iki tam sefer denemesinden sekizi Dış Hat’ta 360 saniyelik ölçüm sınırına ulaştı. Diğer dördü Baskı Hattı’nda kaybetti. İkinci kural sürümü sefer destesine Darbe Topu ekler. Dış Hat’ın rakip destesindeki Onarım ve Koruyucu Kubbe çıkarılarak savunma yığılması azaltılır. Her durak için AI’nın ilk kart zamanı ve sonraki hamle aralığı ayrı belirlenir. Sürüm 1 ile başlayan seferler kayıtlı destesi ve rakip ayarlarıyla sürer.

Altı yerleşim tohumu ve farklı kart basma aralıkları, iki rota için eşleştirilerek sınandı. Kartlar normal savaş komutlarıyla yerleştirildi. Bitişleri savaş motoru üretti.

| Senaryo | Onarım | Bariyer takviyesi |
| --- | --- | --- |
| Normal kayıt akışı | 6/6 sefer, bonus dahil | 6/6 sefer, bonus dahil |
| Rota seçiminde 260 CAN’lık deneme kaydı | 6/6 sefer, 350 CAN ile Baskı Hattı’na giriş | 6/6 sefer, 260 CAN ile Baskı Hattı’na giriş |

Normal koşulda Dış Hat 73–212, Baskı Hattı 50–88, Ana Kasa 64–104 ve Röle İkmali 73–103 saniye sürdü. Düşük CAN denemesinde Onarım bonus sonunda 296–350, Bariyer 206–260 CAN bıraktı. Otomatik sonuçlar fiziksel Android ve oyuncu dengesi kabulüne girdi sağlar. [Tekrarlanabilir denge provası](../../tools/check_expedition_balance.py)
