# Kor Fırlatıcı — S3 mekanik ve üretim brief'i

27 Kasım 2026. CARD-02 / 2.6.0. Kor Fırlatıcı yerel yayın adayında motora ve istemciye bağlı. S3 başlangıç hedefi 25 Ocak 2027. Kart, S3 açıldığında Arena 5’te **1.300 kupa eşiğiyle** ücretsiz ve kalıcı olarak edinilir.

Yerel aday 4 Akım, 135 CAN ve 3,6 saniyelik atış aralığı kullanır. CAN’a isabet eden 16 hasarlık doğrudan atış üç saniye boyunca her saniye 6 yanma hasarı bırakır. Yeni isabet tek etkinin sayacını yeniler ve sahipliği son isabeti yapan fırlatıcıya taşır. Faz ve kalkan doğrudan CAN kaybını önlediğinde yanma oluşmaz. Arındırıcı bir negatif etkiyi mevcut önceliğiyle kaldırır. Kaynak veya hedef yok olduğunda yanma durur.

- [x] Sunucu tikleri, yenileme, tek etki, kaynak ölümü, Arındırıcı, Faz ve kalkan gerçek motorla doğrulandı.
- [x] Arena 5 ve ücretsiz edinim koşulu izole S2/S3 takvim provasında doğrulandı. Altı destelik sınır ve yerleşim motoru aynı giriş yolunu kullanıyor.
- [x] 16 boyalı yön, kart görseli, vuruş/atış sesleri ve Android AAC/OGG türevleri yayın adayında. Yanma durumu sunucu snapshot’ında kalan süre ile gelir.
- [ ] Son sayısal denge ve ses karışımı gerçek cihaz/uzun maç kabulünde kontrol edilir.

Görsel üretimi yerleşik ImageGen ile yapıldı. Ana atlas, Geri Tepme Topu’nun boyalı maden stilini referans alır. Üretim istemleri aynı cihazın geniş seramik ağzını, iri şeffaf kor haznesini ve çift bakır borusunu koruyarak önce sekiz ana yön, ardından sekiz ara açı istedi. Son istem iki arka ara açıyı ağız içini göstermeden yeniden üretti. Teknik ayırma alfa kanalını korur. Namlu konumları yön başına işlendi. [16 yön manifesti](../../client/assets/ui/module-candidates-v1/ember_launcher-directions.json) · [Motor testleri](../../server/tests/game/test_ember_launcher.py)
