# 2.6.0 yayın adayı ve S3 kabulü

27 Kasım 2026. Plan, 18 Ocak 2027 Android yayını ve 25 Ocak 2027 saat 03.00 TRT S3 başlangıcını hedefliyor. S3 ve iki turnuva, yedi gözden geçirilmiş ödül kaynağı ile S2 kapanış kayıtlarına bağlı.

- [x] Yedi Devre Deneyi gerçek savaş motoruyla çözüldü. Yanlış kart, boşta bekleme ve zaman sınırı kontrolleri geçti. Yedinci gün sonunda hesap başına 140 kredi ile 14 Akı tavanı doğrulandı.
- [x] Kalkan probleminin ilk ödül makbuzu, keşif günlüğü ve ödülsüz deste denemesi gerçek yerel HTTP akışı üzerinden doğrulandı. Kayıt hatası, iki eşzamanlı sonuç, çevrimdışı dönüş ve gün değişimi test edildi.
- [x] S3 altı oyuncu kozmetiği, üç takım öğesi ve dört haftanın ödül tahsisleri denetlendi. Üç kaynak haftasında toplam 7.140 kredi, 525 Akı ve 215 hedefli modül parçası var. Kaynak haftalarında Seri Top, Bariyer ve Ray Topu parçaları verilir.
- [x] Simülasyonda mühürlenmiş S2/S3 takvimi ile S2 kapanış kaydı oluşana kadar S3 kapalı kaldı. S3 açıldığında 1.300 kupa ücretsiz Kor Fırlatıcı edinimi, bitişten sonra sahipliğin korunması ve sonraki dönemin kapalı kalması doğrulandı.
- [x] Dosyada imzalı, portre, reklam ve ödeme bileşenleri çıkarılmış 2.6.0 Android adayı hazır. Pakette 16 Kor Fırlatıcı yönü, iki yeni ses ve bunların dört mobil türevi var.
- [x] Kor Fırlatıcı, 30 modüllü yoğun sahnede 600 simülasyon saniyesinde 2.004 atış ve 1.000 yanma tiki üretti. Android boyutlu Chromium penceresinde gerçek zamanlı beş dakikada 30 modül görünür kaldı, savaş bağlantısı ve atış/isabet sesleri sürdü. En uzun gözlenen kare aralığı 493 ms.
- [x] Kor Fırlatıcı görseli, oyuncunun kendi ve ziyaret ettiği profil destelerinde, takım istek seçicisi ve açık istek listesinde, maç sonu katkı satırında ve büyük kartta doğrulandı. Chromium masaüstü ve Android öykünmesinde aynı boyalı WebP yüklendi. Eski adla gelen kayıtlar ile koleksiyon yüklenmeden gelen takım istekleri sabit modül kimliğini kullanır. [Ekran regresyonu](../../e2e/release221-social.spec.js)
- [x] Adayın AAB imzası ve yapısı doğrulandı. Aynı derlemenin 2.6.0 (19) APK'sı, ağ erişimi kapalı yerel Android emülatöründe kuruldu ve soğuk açılışı tamamladı.
- [ ] Son Android cihazında ses dengesi ve Kor Fırlatıcı’nın uzun maç davranışı.
- [ ] Gerçek S2 kapanış/ödül kayıtlarının 25 Ocak’ta doğrulanması. Onay sonrası S3 yayın verisinin ve Android dağıtımının belirlenen takvimde uygulanması.
- [ ] İzinli örneklemle baz çizgisi, pilot ve D1/D7 pencereleri tamamlandıktan sonra devam/düzelt/durdur kararı.

Kilitli 2.6.0 ürün kaynağına karşı yapılan sunucu provası, yalnız `qa_reports` altındaki aday kopyayı mühürler. [Takvim provası](../../tools/rehearse_s3_server_profile.py) · [Yayın planı](releases/2.6.0.md) · [Pilot karar ölçütleri](liveops-experiment-decisions.md)

İmzalı AAB SHA-256 `9034f36f263e0903f0c64c9f9a606bedc41b61073486c3170ca87ca668c376af`.
