# QA-01 · Windows WebKit çizim ayrıştırması

25 Kasım 2026. Bu belge geçmiş WebKit ölçümlerini saklar. Zorunlu CI
kare bütçesi masaüstü Chromium ve Android Chrome için geçerlidir.

19 Kasım. `qa250-webkit-diagnostic-summary.json` kısa tanı örneklerini saklar.
Sahne canlıdır ve modül sayısı örnekler arasında değişir; bu veri eşlenmiş
denge deneyi veya nihai FPS kabulü değildir. İlk ve izole normal koşuların
FAIL sonucu `qa250-webkit-frame-observation.json` içinde korunur.

Filtre, gölge, animasyon, resim, arena ve dönüşüm ayrıştırmaları tek başına
bütçeyi sağlamadı. Yerleşim containment denemeleri de yeterli olmadı. Gerçek
boyut okumalarının süreleri kaydedildi; yalnız bu kayıtlar ana ürün nedenini
kanıtlamaz. Bütün stilleri veya layout'u kaldıran tanı deneyleri kabul sayılmaz.

Kurulu Playwright1.62.1 `coreBundle.js` Windows başlatma kodunda
`--disable-accelerated-compositing` ekliyor. Yalnız tanı kopyasında bu bayrak
çıkarıldığında da p95 yaklaşık61–63ms;34ms kapısını karşılamadı. Ürün/CI
ayarlarına bu geçersiz kılma eklenmedi. Tarihsel donmuş2.4.0-rc2 Windows
kaydı da bütçe FAIL gösterir; güncel başarısızlık tek başına yeni kozmetikleri
veya yeni kartı neden ilan etmez.

Kalite, çözünürlük, örnek süresi, bütçe ve test matrisi değiştirilmez.
Mevcut macOS15 WebKit CI işi aynı kapıyı korur. Ayrı Android native ölçümü
PASS; bu sonuç macOS doğrulaması yerine kullanılamaz. Ürün üzerinde geniş
CSS/3D yeniden yazımı için yeterli kanıt oluşmadı; mevcut sanat yönü korunur.

Son App yaşam döngüsü kaynağında tek başına yön/hareket tekrarı da FAIL:
7,225sn/18 kare, iş evresi ve `gs-recoil-sled` adı mevcut, gözlenen kayma sıfır.
`qa250-webkit-motion-observation.json` ham örnekleri ve kaynak hash'lerini tutar.
Önceki kaynakta bu hareket kontrolü başarısız olarak kaydedildi.

20 Kasım'da Geri Tepme Topu'nun animasyon süresi ilk iş pozunun ekrana
uygulandığı kareden başlatıldı. Gecikmiş kareler yeni atışı artık vaktinden
önce bitirmiyor. Bütün sunum aralığını kaçıran eski atışlar atlanıyor.
Yön, kayma ve yoğun savaş testleri masaüstü Chrome, Android Chrome
öykünmesi ve Windows WebKit'te toplam 6/6 geçti. WebKit örneğinde 67 karenin
3'ünde iş evresinde kayma görüldü. Sabit taban ve yoğunluk sınırları geçti.
Eski başarısız gözlem kendi kaynak hash'iyle arşivde duruyor.

Aynı yön ve yoğunluk testleri macOS WebKit ve Chromium CI matrisine
eklendi. Genel Windows WebKit kare bütçesi tekrarında boş sayfa p95 17 ms,
savaş p95 134,5 ms, 206 kare ve 9,5 FPS ölçüldü. 34 ms sınırına, asgari
300 kareye ve takılma oranı koşuluna ulaşılamadı. Son ölçüm
`qa250-webkit-frame-observation.json` içindeki `post_motion_fix` alanında.
