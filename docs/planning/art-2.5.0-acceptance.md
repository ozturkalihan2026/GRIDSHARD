# S2 sanat üretimi — altı öğe için kabul listesi

19 Kasım 2026. COS-05: **dalda teknik kabul tamamlandı**. Altı özgün
SVG kaynak, renderer/katalog, kilitli önizleme ve gerçek sahiplik/kuşanma
akışı hazır. Canlı yayın, operatör S2 onayı ve son native kabulü değildir.

| Önerilen kimlik | TR / EN | Kompozisyon | Önerilen tek kaynak |
| --- | --- | --- | --- |
| magnetic_bridge_frame | Manyetik Köprü Çerçevesi / Magnetic Bridge Frame | İki kalın kemer, üstte bağlayıcı kilit; portreyi örten ince kablo yok | S2 sezon yolu |
| magnetic_bridge_background | Manyetik Köprü Zemini / Magnetic Bridge Background | İki kenara oturan tek geniş köprü; metnin ortası sakin | S2 sezon yolu |
| copper_weave_frame | Bakır Örgü Çerçevesi / Copper Weave Frame | Köşelerde üst üste geçen yassı geniş şeritler | S2 sıralama |
| copper_weave_background | Bakır Örgü Zemini / Copper Weave Background | İki kenarda yön değiştiren büyük örgü paneller; küçük ikon tekrarı yok | S2 sıralama |
| broken_ring_frame | Kırık Halka Çerçevesi / Broken Ring Frame | Üç asimetrik halka parçası ve tek büyük açıklık | 2027-W03 |
| broken_ring_background | Kırık Halka Zemini / Broken Ring Background | Merkezden uzak üç büyük kırık levha; çerçevenin büyütülmesi değil | 2027-W03 |

Ortak referans [sanat yönü](../SANAT_YONU_VE_GORSEL_YAYIN_KAPISI.md). Geometriler
[mevcut brief'ten](two-cycle-art-manifest.md) gelir; yeni sanat yönü açılmaz.
Üç ayrı siluet, geniş pahlar, sol üst ışık ve sakin lacivert metin alanı
mevcut Tersane çerçevesi ve profil simgesiyle yan yana incelendi.

- [x] Kaynaklar mevcut profil simgesi ve Tersane referansı yanında incelendi (`qa_reports/cos05-artboard.png`).
- [x] Altı özgün SVG, ayrı design_id ve renk dışındaki geometri; aynı geometrinin renk varyantı reddediliyor.
- [x] Katalog/üretici eski pattern sınırını aştı; donmuş S1'in15 öğesi aynen korunuyor.
- [x] 320/393 px TR/EN kilitli/seçili/sahip olunan; Chromium, Android Chrome ve WebKit öykünmesi.
- [x] Kendi/ziyaret profili, seçici, koleksiyon; yeniden açılışta sunucu seçimi korunuyor.
- [x] Kaynak/hash ve32KB/öğe sınırı; toplam17.166 bayt, çerçeve128×128/zemin640×240. Fiziksel cihaz bütçesi son QA kapısında.
- [x] Yalnız competition havuzu; üç çift tekil, S1 ödülleri tekrar edilmeden taslak S2 kaynaklarına ayrıldı.
- [x] Üç kaynak haftası (Zırh/Onarım/Takviye) S1 temel bütçesiyle hesaplandı:7.140 kredi/525 Akı/234 parça.

`tools/prepare_s2_reward_draft.py` ayrı, etkisiz bir S2 taslağı üretir.
Genel runtime dönem adaptörü, operatör/ekonomi onayı, canlı sahiplik
uzlaştırması ve son native kabulü taslakta özellikle false kalır. Kaynak
katalogda0 yayın/0 tahsis; sanat stoğu onaylı olması oyuncuya hak vermez.

Son doğrulama: sunucu52 PASS, taslak3 PASS, istemci803 PASS, paketleme15 PASS.
Geniş zemin düzeltmesinden sonraki21 senaryoda19 PASS; iki dil/kaydırma
yarışı düzeltildikten sonra ilgili altı tarayıcı senaryosu6 PASS. Bu25 ayrı
senaryo veya kesintisiz21 PASS iddiası değildir. Kilitli öğeler kuşanılamıyor;
önizleme cosmetics API'sine yazmıyor. Portre merkezleri alpha0; her zeminin
geniş ve dar şeritte dört kenarı alpha255. SVG `preserveAspectRatio="none"`
kupa tarafında kalan boşluğu giderir.

Normal web paketi üretildi (`1824d734a6ee8786`); dist köküyle katalog/hash
doğrulaması25 öğede geçti. Yayın numarası2.4.0/15 değişmedi. Son native ve
sanatın kullanıcı kabulü RELEASE-02 kapsamındadır; COS-02 üst işi kapanmaz.
