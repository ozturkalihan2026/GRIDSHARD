# 2.8.1 düzeltme paketi

2.8.0 üretim kaynakları temel alındı. Web ve sunucu 2.8.1’e geçirildi. Geçiş sırasında açık maç ve soket kalmadığı doğrulandı, PostgreSQL ve çalışma zamanı yedeği alındı. Geçişten sonra dış HTTPS, PostgreSQL, Redis ve 2.8.0 istemci uyumluluğu doğrulandı.

Android sürüm kodu 22. İmzalı paket, Türkçe ve İngilizce notlarla Google Play Üretim kanalına tam dağıtım için gönderildi. Play Console yerel hata ayıklama sembolleri için bir uyarı gösterdi. Desteklenen cihaz tablosunda fark görülmedi.

3 Aralık 2026’da kullanıcı Google Play güncellemesini fiziksel Android cihazda doğruladı. Hesap, deste ve bakiye korundu. Maç ödülü bir kez işlendi ve Mühendis Sandığı kartında “Sezon 2’de açılacak” bilgisi görüldü.

## Oyuncuya yansıyan düzeltmeler

- Uç hesabı Sezonluk Devre Emirlerine ve açık haftalık ve takım turnuvalarına katılabilir. Bireysel sıralamalarda görünmez. Gerçek sunucu yapılandırmasında hesap yetkisi ve sıralama görünürlüğü doğrulandı.
- Mühendis Sandığı kartında “Sezon 2’de açılacak” yazıyor. Sezon 2, Sezon 1 ödül kapanışının ardından 4 Ocak 2027 saat 03.00 TRT için planlı. Sandık, sezonun genel açılışıyla kazanılabilir.
- Ödül isteğinin tekrarlanması, ekran değişimi sırasında gelen eski yanıtlar, savaştaki efekt zamanlaması ve yerel AI komutlarının tekrar işlenmesi için düzeltmeler eklendi.

## Doğrulama

- Geliştirme verisiyle 833 istemci testi ve 15 paket testi geçti. Yayımlanmış veriyle çalıştırıldığında aynı 12 istemci testi hem 2.8.0’da hem 2.8.1’de geliştirme kadrosu veya yerel dosya beklentilerine takıldı.
- Mühendis Sandığı için sekiz mobil tarayıcı testi geçti. Türkçe ve İngilizce açılış notu yayımlanmış takvimle hazırlanan 2.8.1 kaynağında ayrıca doğrulandı.
- 2.8.0 ve 2.8.1 arasında 14 HTTP uyumluluk senaryosu geçti. Sezon 2–5 takvimi, ödül bütçeleri ve kapanış kapıları doğrulandı.
- Sunucu paketinin SHA-256 özeti `c01af1862fa4af780cd67c2f8252d51d4069c45cd714053ba76754e4a454bb2d`. Google Play’e gönderilen AAB’nin SHA-256 özeti `9d1d31b927cb98178b70b780a41ffaad76a06431f8d5423f1b0d96b4e15720ae`.

Çalışma kopyası geliştirme verilerini kullanır. Üretim takvimi ve 2.8.1/22 kimliği, imzalı Android paketi ve sunucu imajı için kullanılan mühürlü kaynak kopyasına uygulandı.
