# Savaş ekranında oynanan etkinlikler

28 Kasım 2026 · Tasarım ve prototip sırası

Oyuncu Etkinlikler ekranından kuralları, sıralamayı ve ödülleri görür. Başlat düğmesi mevcut Devre Savaşı ekranını açar. Altılı deste, çekirdek, Akım, vuruş ve isabet efektleri burada çalışır. Etkinliğe göre arena görseline kapı, hareket şeridi veya takım alanı eklenebilir. Hedef ve sayaçlar savaş ekranından takip edilir.

## Devre Seferi · 2.7.0

Rota kartı seferi başlatır, kaydedilmiş durağı gösterir ve iki durak arasında onarım veya deste takviyesi sunar. **Karşılaşmaya gir** ve **Karşılaşmaya dön** düğmeleri Devre Savaşı ekranını açar. Oyuncu her durakta altı modülüyle AI rakibine karşı savaşır. Çekirdeğin kalan canı ve verilen takviye bir sonraki durağa taşınır. Sonuç ekranından rota kartına dönülür. Paket ve sezon takvimi mevcut plandan ilerler.

## Kapı Savunması · Haftalık PvE, S6 ikinci hafta

İlk pencere 31 Mayıs–7 Haziran 2027, Türkiye saatiyle 03.00. Dönüş S8 ikinci haftaya ayrıldı. Canlı giriş koleksiyon destesi, zorluk, bağlantı sonrası devam, sıralama ve ödül kabulünden sonra etkinleşir. [Haftalık etkinlik takvimi](season-rotation-and-mail.md)

| Kural | Uygulama |
| --- | --- |
| Deste | Oyuncu koleksiyonundan kilidi açık altı farklı saldırı modülü ve bir çekirdek seçer. Etkinlik, sıralamada karşılaştırılabilir sonuçlar için seviyeleri eşitler. Altı saldırı modülü bulunmuyorsa giriş ekranı hangi koşulun eksik olduğunu açıklar. |
| Arena | İlk savunma modülü maç başında, sonrakiler savaş saatiyle saniyede bir karşı devrenin 3. satır 5. sütununda çıkar. Sahadakiler aynı anda birer hücre ilerler. Alt sıra sağdan sola, orta sıra soldan sağa, üst sıra sağdan sola geçilir. 14 yol hücresinin ardından sol üstteki kapı gelir. |
| Akım ve değişim | Oyuncu saniyede 1 Akım kazanır. Kendi aktif saldırı modüllerinden birini sökebilir. Sökme Akım iadesi vermez. Bir sonraki kart, normal Akım bedeliyle açılan hücreye yerleşir. |
| Birleştirme | Oyuncu aynı tür ve seviyedeki iki aktif saldırı modülünü seçer. İlk seçilen hücrede aynı türün bir üst seviyesi kalır, ikinci hücre boşalır. Modüller 15. seviyeye kadar birleştirilebilir. Kaynak seviyesi 1–5 için 3, 6–10 için 4 ve 11–14 için 5 maç içi Akım harcanır. Oyuncu onaydan önce sonucu ve bedeli görür. |
| Her beş imha | Sahadaki tüm savunmalar ve yeni gelenler bir üst seviyeye geçer. Sahadakilerin kalan CAN oranı korunur. Oyun saati güçlendirme seçimi boyunca durur. Sunucu birini seçmek üzere iki seçenek sunar. Pilot seçenekleri **Çekirdek gücünü doldur**, **Ek Akım al** ve **Hattı zayıflat**. |
| Koşunun sonu | Kapıyı geçen modül çekirdeğe hasar verir. Çekirdeğin CAN'ı kalsa bile üçüncü ihlalde koşu biter. Sonuç özeti imha, ulaşılan seviye ve üç ihlal sınırını gösterir. |
| Haftalık sıralama | Hesabın en iyi koşusu toplam imhaya göre sıralanır. Eşitlikte az kapı ihlali, ardından kısa aktif savaş süresi öne geçer. Seçim süresi sıralama zamanına eklenmez. Sıra ve koşu geçmişi sunucu sonucundan hesaplanır. |
| Ödüller | İlk hedeflere ulaşan oyuncuya birer kez seçili saldırı modülü parçası veya Devre Kredisi verilir. Haftalık sıralama ödülüne o döneme özgü arma veya profil arka planı eklenebilir. İçerik ve miktarlar etkinlik açılmadan Ödüller sekmesinde görünür. Katılım ücretsizdir. |

Yerel prototip mevcut Devre Savaşı ekranında 14 hücreli rota ve altı saldırı kartlık sabit bir test destesiyle oynanır. Rota, kapı, üç sayaç ve güçlendirme seçimi arenada görünür. Sunucu kapı hasarını, seçimi ve maç saatini yönetir.

Yerel deneme için `GRIDSHARD_E2E_GATE_DEFENSE=1` ile `python tools/e2e_server.py` çalıştırılır. `http://127.0.0.1:8879/?gateDefense=1` adresinden **Etkinlikler → Kapı Savunması → Test savaşına gir** izlenir. Canlı giriş için sıradaki işler koleksiyondan deste seçimi, zorluk eğrisi, kopma sonrası devam, haftalık sıralama ve ödül teslimidir. Akım ve can değerleri oyuncu testleriyle değerlendirilir.

15. seviyeye maç içinde ulaşılabilmesi için yeni yerleştirilen saldırı kartları, savunma seviyesinin bir altından başlar. Bu başlangıç seviyesi en az 1, en çok 14 olur ve savaş ekranında görünür. Saldırı gücü ve azami CAN her seviyede birinci seviye değerinin %60'ı kadar artar. Birleşen modül iki kaynağın toplam kalan CAN oranını ve daha uzun atış bekleme süresini alır. Saniyelik giriş için ilk savunma modülü 64 CAN ile başlar ve sonraki seviyelerde azami CAN 12 artar. Bu değerler pilot dengesi için denenir.

## Ortak Devre · Sezonluk 2’ye 2 adayı

Her oyuncu kendi altılı destesini ve kendi Akımını yönetir. Takım ortak çekirdeği savunur. İki oyuncunun yerleştirme bölgeleri ve yoldaş modülleri aynı savaş ekranındaki konum ve takım işaretleriyle ayırt edilir. İlk pilotta rakip çekirdeğin yıkılması beraber kazanılan maç sonucunu üretir. Özel odada dört oyuncuyla denendikten sonra eşleşme sırası açılabilir.

Etkinlik sıralaması, oyuncunun takım arkadaşlarıyla aldığı sonuçlardan oluşur. Berabere kalma, yeniden bağlanma, ayrılma, aynı rakiplerle puan kasma ve oyuncu değişiklikleri pilotta sınanır. İlk galibiyet ve galibiyet hedefleri kaynak seçimi sunabilir. Sezon sonunda üst sıralara o döneme özgü ikili takım arması veya zafer efekti verilebilir. Takım kupalarından bağımsız bir etkinlik sıralaması tutulur.

## Yayına alma sırası

1. Kapı Savunması kural prototipi ve Devre Savaşı ekranında oynanabilir pilot.
2. Kapı Savunması için TR/EN mobil görünüm, skor hesabı, sıralama ve ödül teslimi. Tekrar bağlanma, kapanıştan önce başlayan koşular, eşitlik ve tekrar ödül talepleri ayrı ayrı sınanır.
3. 2’ye 2 için mevcut hedefleme ve komut akışını dört oyuncuyla doğrulayan özel oda. Eşleşme ve sezon ödülleri dört oyunculu testten sonra bağlanır.

Yeni etkinlikler her içerik paketine bir yeni etkinlik ilkesine göre, mevcut takvimde uygun bir sonraki pakete yerleştirilir. Kural, tarih ve ödül listesi sunucudan açılır. Sezon veya etkinlik kapanışında sıralama kesinleşir ve ödüller mesaj kutusundan bir kez teslim edilir. Ardından sıradaki etkinliğin açılış tarihi ve ödülleri sistem mesajında duyurulur.
