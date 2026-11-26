# S3 Devre Deneyi pilot kararı

Gözlem, 25–31 Ocak 2027 UTC pilotu ve bir tam D7 takip penceresini kapsar. Başlangıç, ilk başarı, tekrar, başarısızlık, iptal ve başarı süresi sınıfları sunucuda gözlenir. Ürün ölçümü, oyuncunun mevcut analitik iznini gerektirir. Cüzdan işlemi tamamlandıktan sonra ölçüm kuyruğa girer. Tekrarlanan istekler aynı olay anahtarını kullanır.

| Karar | Ölçüt |
| --- | --- |
| Devam et | Gözlem kapsaması doğrulanır. En az 30 benzersiz izinli oyuncu ilk hafta deneye başlar. Tamamlanan pencerede en az %40 ilk başarı görülür. Çift ödül, kayıp hak ve engelleyici cihaz sorunu bulunmaz. |
| Düzelt ve yeniden gözle | Yeterli örneklemde ilk başarı %40 altında kalır, tek problemde başarısızlıklar yoğunlaşır veya testte hedefin/ödülün anlatımı belirsiz çıkar. |
| Durdur | Çift ödül, eksik cüzdan kaydı, eski oturumun yanlış güne yazılması veya ürün ölçümü dışında bir veri sızıntısı doğrulanır. `daily_challenge` duraklatması yeni oturumları kapatır. |
| Kararı ertele | Ölçüm kapsaması kayıplı veya örneklem 30 oyuncudan az. Geçerli D1 ve D7 pencereleri kapanana kadar tutma etkisi hakkında sonuç çıkarılmaz. |

İlk iki haftalık karşılaştırma, pilot öncesindeki normal Etkinlikler görüntülemeleri ve mevcut izinli yeni, mevcut ve geç katılan oyuncu gruplarıdır. D1 ve D7, UTC günleri tamamlandığında aynı kohort tanımıyla okunur. Anlık takip bütün oyuncuları temsil edemez. İzin seçimi, başlama ilgisi ve cihaz dağılımı yanlılık kaynaklarıdır. Aynı kişinin tekrarları onu yeni katılımcı yapmaz. Düşük hücreler mevcut gizleme kuralına tabidir.

Gerçek pilot ve baz çizgisi henüz gözlenmedi. Karar eşikleri ilk sonuçlardan önce kaydedildi. [Ölçüm şeması](../../server/app/analytics_journey.py) · [Yerel toplu rapor](../../tools/product_analytics_report.py)
