# Sezon 6 · Eşik Siperi

Eşik Siperi, 3 Akımlık ve 270 CAN’lı ender savunma modülü. Rakip hasarı CAN’ı ilk kez yarıya veya altına indirdiğinde hayattaysa kendine **54 CAN, 4 saniye** kalkan verir. Kalkan, eşiği geçiren vuruştan sonraki hasarı emer. Yeteneklerle tavan **62 CAN**. Çekirdek ve takım arkadaşları bu kalkanı almaz. EMP ile kesilme, ani öldürücü hasar veya dört saniye bekleme karşı oyun sağlar.

| Aynı taban gövdeye gelen hasar | Korumasız 270 CAN | Eşik Siperi 270 CAN |
| --- | --- | --- |
| 100 CAN’lık art arda vuruşlar | 3. vuruşta yıkılır | 4. vuruşta yıkılır |
| 135 CAN’lık art arda vuruşlar | 2. vuruşta yıkılır | 3. vuruşta yıkılır |
| Tek vuruşta 270 CAN | Yıkılır | Yıkılır, kalkan açılmaz |
| Eşik vuruşunda EMP, ardından normal hasar | Koruma yok | Koruma yok |

Motor testi 134, 1 ve 60 CAN hasar sırasını uyguladı. Eşiği geçiren vuruş CAN’ı 135’e indirdi. Sonraki 60 CAN’lık vuruşun 54 CAN’ını kalkan karşıladı. Onarım ve ikinci eşik geçişi yeni kalkan oluşturmadı. Hasarın süresi ve galibiyet oranı canlı pilotta ölçülecek. [Motor testi](../../server/tests/game/test_threshold_shield.py)

Gövde 16 ayrı dönüş yönü, sarı kalkan efekti ve WAV, OGG, AAC sesleriyle hazırlanır. Sezon açıldığında Arena 10’da 3.650 zirve kupasında ücretsiz, seviye 1 ve kalıcı olarak açılır. İzole provada sezon öncesi, 3.649 kupa, açılış anı ve sezon sonu sınandı. [Varlık üretimi](../../tools/generate_threshold_shield_assets.py) · [Katalog ve takvim provası](../../tools/prepare_s6_candidate.py)

## Güncel modül çizimi

Yerleşik ImageGen ile hazırlanan mavi çelik siper, iki kilitli zırh kanadı ve ışıklı bir ek yerinden oluşuyor. Atlasın 16 karesi ortak taban çizgisine ve tek ölçeğe yerleştirildi. Kart ve savaş hücresi aynı çizimleri kullanıyor. [Kaynak atlas](../../native-assets/module-atlases/threshold-shield.png) · [Kare manifesti](../../client/assets/ui/module-candidates-v1/threshold_shield-directions.json)

### Atlas istemi

> Use case: stylized-concept.
> Asset type: production 4×4 sprite atlas for GRIDSHARD's Eşik Siperi (Threshold Bulwark), one original defensive module. Input images are style, defense palette, material, and fixed elevated battle-camera references, not geometry to reproduce. Render a distinctive near-square armored vault gate on a low octagonal pedestal. Two thick, silver-edged cobalt locking jaws meet at a clean vertical cyan seam; one small amber diamond latch and two restrained gold hinge caps. Give the rear believable navy heat vents and a cobalt power housing, without copying the front design onto the rear. The face reads as armor that closes at a threshold. No weapon, dome, projecting widescreen, oversized crystal, or rectilinear stacked gray boxes. Match the reference's chunky hand-painted 3D hard-surface game art: large polished bevels, deep midnight outlines, bright cobalt and silver, controlled cyan accents, warm gold highlights, directional key from upper left. Prioritize a distinct, readable silhouette at 40 px.
>
> Output exactly 16 COMPLETE images of this SAME physical shield device on a genuinely transparent SQUARE canvas. Strict 4 columns and 4 rows, equal square cells, one whole object centered near the lower-middle of each cell, 12% clear gutter on each edge, aligned pedestal and scale, ample transparent space between objects. Fixed elevated orthographic camera, consistent materials, grounding and proportions. Row-major object yaw increments of 22.5 degrees clockwise from view 1, a front three-quarter view, through a full 360-degree turn, with the back visibly different at the opposing view. Crisp clean edge with genuine transparent alpha. No backgrounds, floor, cast ground shadows, grid lines, checking pattern, numbers, letters, captions, extra props, borders, watermark or UI.
