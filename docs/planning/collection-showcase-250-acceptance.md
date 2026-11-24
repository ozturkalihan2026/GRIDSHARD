# UI-04 · Sezon ve takım vitrini

19 Kasım 2026 · dal kabulü. Sürüm/canlı/S1 değişmedi.

Koleksiyon, oyuncunun kendi portresinde ve varsa takımının adında gerçek
sanatı gösterir. Her öğede kaynak, ücretsiz edinim/katkı/prestij ayrımı,
kilit nedeni, kazanıldı ve kuşanıldı durumları bulunur. Sahip olunan öğenin
butonu mevcut kozmetik düzenleyicisini açar; önizleme kuşanma isteği göndermez.
Takım stoğu olmayan temalarda sahte takım önizlemesi gösterilmez. Yeni
premium/gerçek para yolu yoktur; mevcut kazanılmış haklar silinmez.

Dönem arşivi yalnız yayımlanmış veya emekliye ayrılmış katalog kaynağından
üretilir. Draft S2 tarihi, yayın veya kazanım kanıtı olarak gösterilmez.
Katalog henüz yayımlanmamışsa kilit nedeni kaynağın açılmadığını söyler.
Ücretsiz mağaza setleri rekabet stoğu gibi tanıtılmaz. Sahiplik yalnız
sunucudan gelen oyuncu/takım unlock listeleri ve seçimiyle belirlenir.

Takım uyarıları ve TR/EN kuralı ilk üç gün kayıt /4. gün eşleşme /5–7. gün
savaş biçimindedir. Eski cumartesi/sabit beş katkı puanı metni kaldırıldı;
güncel katkı eşiği ve saat turnuvanın kendi sunucu yanıtından gösterilir.
Mühendis Kasası'nın gerçek UTC pazartesi yenilenme kuralı değiştirilmedi.

Devre Emirleri'ndeki açılır kaynak rehberi; günlük emir/uygun maç gelirinin
sezon arasında sürmesini, giriş/yol/sezonluk emirlerin açık sezon istemesini
TR/EN açıklar. Kesin tutarları zaten ECON-02'nin sunucu kaynaklı ödül satırları
gösterir. Kapalı rollout için yeni miktarlar vaat edilmez. Temel kaynak için
sıralama veya alışveriş zorunluluğu yaratılmaz.

Kabul: istemci806 PASS, sunucu kozmetik52 PASS, paketleme15 PASS. Gerçek
yerel API'li21 sezon kozmetiği senaryosu üç tarayıcıda geçti. Eski vitrin
testindeki iki metin beklentisi yeni alt satırlara uyarlandı; ayrı takım
vitrini koşusunda3 PASS. Böylece24 benzersiz senaryo kapsandı; ilk24'lük
koşunun başarısız üç testini gizleyen kesintisiz24 PASS iddiası yoktur.
320/393 px TR/EN, kilit, gerçek hakla kuşanma, yeniden giriş ve ziyaret profili
kapsanır. Kendi/ziyaret kimlik şeritleri görsel incelendi; kupa tarafı kaplı,
isim ve portre okunaklıdır. Son fiziksel cihaz kapısı QA/RELEASE-02'de kalır.

Kaynaklar: `client/src/collection-view.js`, `tools/prepare_liveops_rewards.py`,
`client/tests/collection-view.test.js`, `e2e/season-cosmetics.spec.js`,
`e2e/liveops-cosmetics.spec.js`. Yerel loglar `qa_reports/ui04-*` altındadır;
kişisel test çıktıları sürüm paketine alınmaz.
