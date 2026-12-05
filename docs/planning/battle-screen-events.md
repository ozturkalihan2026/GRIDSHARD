# Savaş ekranında oynanan etkinlikler

28 Kasım 2026 · Tasarım ve prototip sırası

Oyuncu Etkinlikler ekranından kuralları, sıralamayı ve ödülleri görür. Başlat düğmesi mevcut Devre Savaşı ekranını açar. Altılı deste, çekirdek, Akım, vuruş ve isabet efektleri burada çalışır. Etkinliğe göre arena görseline kapı, hareket şeridi veya takım alanı eklenebilir. Hedef ve sayaçlar savaş ekranından takip edilir.

## Devre Seferi · 2.7.0

Rota kartı seferi başlatır, kaydedilmiş durağı gösterir ve iki durak arasında onarım veya deste takviyesi sunar. **Karşılaşmaya gir** ve **Karşılaşmaya dön** düğmeleri Devre Savaşı ekranını açar. Oyuncu her durakta altı modülüyle AI rakibine karşı savaşır. Çekirdeğin kalan canı ve verilen takviye bir sonraki durağa taşınır. Sonuç ekranından rota kartına dönülür. Paket ve sezon takvimi mevcut plandan ilerler.

## Kapı Savunması · Haftalık PvE, S6 ikinci hafta

İlk pencere 31 Mayıs–7 Haziran 2027, Türkiye saatiyle 03.00. Dönüş S8 ikinci haftaya ayrıldı. [Haftalık etkinlik takvimi](season-rotation-and-mail.md)

| Kural | Uygulama |
| --- | --- |
| Deste | Her maç oyunda açık olan saldırı modüllerinden rastgele altı farklı kart dağıtılır. Altısı da Sv.1 başlar. |
| Arena | İlk rastgele savunma modülü maç başında çıkar. Savaş saatiyle her 2 saniyede bir sahadaki modüller bir hücre ilerler ve girişte mevcut savunma seviyesinde rastgele bir modül çıkar. 14 yol hücresinin ardından sol üstteki kapı gelir. |
| Akım ve değişim | Oyuncu saniyede 1 Akım kazanır. Kendi saldırı modülünü sökme alanına sürükleyebilir. Bir sonraki kart açılan hücreye yerleşir. |
| Birleştirme | Aynı tür ve seviyedeki modülü raftan veya devreden hedef modülün üzerine sürükle. Rafta yazan modülün Akım bedeli bir kez ödenir. Hedef yükselir ve yeşil ok görünür. Modüller 15. seviyeye kadar birleştirilebilir. |
| Seviye | Her beş imhada savunma seviyesi artar. Sahadaki modüllerin CAN oranları korunur, yeni modüller aynı seviyede gelir. |
| Güçlendirme | Her 20 saniyelik aktif oyun süresinde iki seçenek çıkar. Seçim sırasında oyun saati durur. |
| Koşunun sonu | Kapıyı geçen modül çekirdeğe hasar verir. Çekirdeğin CAN’ı kalsa bile üçüncü ihlalde koşu biter. Sonuçta imha, seviye ve ihlal sayısı görünür. |
| En iyi koşu | Önce toplam imha, eşitlikte daha az ihlal ve ardından daha kısa aktif savaş süresi değerlendirilir. |
| Ödül | 10 imha 60 Devre Kredisi ve 6 Akı, 60 aktif saniye 45 Devre Kredisi ve 4 Akı, 90 aktif saniye 75 Devre Kredisi ve 6 Akı kazandırır. Ödüller koşu bitince etkinlik haftasında eşik başına bir defa verilir. |

Raftaki ve yeni yerleşen saldırı modülleri seviye 1’dir. Oyuncu modülleri devre tahtasında birleştirerek yükseltir. Saldırı gücü ve azami CAN her seviyede birinci seviye değerinin %60’ı kadar artar. Birleşen modül iki kaynağın toplam kalan CAN oranını ve daha uzun atış bekleme süresini alır. Savunma modüllerinde Sv.1 CAN değeri 64’tür. Her seviyede azami CAN 12 artar.

### Günün Koşusu

Kapı Savunması açıkken Günün Koşusu her gün 03.00 TRT’de yenilenir. Aynı günün koşuları aynı saldırı destesini, savunma sırasını ve otomatik yerleştirme kuralını kullanır. Hesap başına en iyi tamamlanan koşu sıralamaya yazılır. Önce aktif dayanma süresi, eşitlikte imha sayısı ve ardından daha az kapı ihlali değerlendirilir.

Gün kapanınca ilk üçe sırasıyla 150, 100 ve 75 Devre Kredisi, birinciye ayrıca Kapı Nöbetçisi rozeti gönderilir. Eşit derece aynı ödülü alır. Ödüller Mesaj Kutusu’ndaki kasadan açılır. Gün sınırını geçen koşu Kapı Savunması’nın haftalık eşiklerine sayılır. Günlük sıralama için koşunun kapanıştan önce tamamlanması gerekir.

## Ortak Devre · Sezonluk 2’ye 2 adayı

Her oyuncu kendi altılı destesini ve kendi Akımını yönetir. Takım ortak çekirdeği savunur. İki oyuncunun yerleştirme bölgeleri ve yoldaş modülleri aynı savaş ekranındaki konum ve takım işaretleriyle ayırt edilir. İlk pilotta rakip çekirdeğin yıkılması beraber kazanılan maç sonucunu üretir. Özel odada dört oyuncuyla denendikten sonra eşleşme sırası açılabilir.

Etkinlik sıralaması, oyuncunun takım arkadaşlarıyla aldığı sonuçlardan oluşur. Berabere kalma, yeniden bağlanma, ayrılma, aynı rakiplerle puan kasma ve oyuncu değişiklikleri pilotta sınanır. İlk galibiyet ve galibiyet hedefleri kaynak seçimi sunabilir. Sezon sonunda üst sıralara o döneme özgü ikili takım arması veya zafer efekti verilebilir. Takım kupalarından bağımsız bir etkinlik sıralaması tutulur.

## Yayına alma sırası

1. Kapı Savunması kural prototipi ve Devre Savaşı ekranında oynanabilir pilot.
2. Kapı Savunması için TR/EN mobil görünüm, skor hesabı, sıralama ve ödül teslimi. Tekrar bağlanma, kapanıştan önce başlayan koşular, eşitlik ve tekrar ödül talepleri ayrı ayrı sınanır.
3. 2’ye 2 için mevcut hedefleme ve komut akışını dört oyuncuyla doğrulayan özel oda. Eşleşme ve sezon ödülleri dört oyunculu testten sonra bağlanır.

Yeni etkinlikler her içerik paketine bir yeni etkinlik ilkesine göre, mevcut takvimde uygun bir sonraki pakete yerleştirilir. Kural, tarih ve ödül listesi sunucudan açılır. Sezon veya etkinlik kapanışında sıralama kesinleşir ve ödüller mesaj kutusundan bir kez teslim edilir. Ardından sıradaki etkinliğin açılış tarihi ve ödülleri sistem mesajında duyurulur.
