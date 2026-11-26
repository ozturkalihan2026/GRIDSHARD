# Ödülsüz deste denemesi

Etkinlikler ekranındaki **Ödülsüz deste dene** düğmesi kayıtlı altılıyı Dengeli AI karşısında açar. Sunucu her kartın hesabın ulaştığı arena veya geçerli eski edinim haklarıyla açık olduğunu kontrol eder. Sunucu, iki tarafı başlangıç seviyesinde ve günlük meta avantajı olmadan kurar. Laboratuvar, normal AI savaşının tahta, komut ve durum akışını kullanır.

Maç sonucu ödülsüz yerel deneme türünde işlenir. Hesap kupası, savaş deneyimi, sandık, Devre Kredisi, görev ve turnuva puanı üretmez. Oyuncu koleksiyondaki mevcut deste düzenleyicisini kullanarak geçerli altılıyı kaydedebilir ve aynı akıştan yeniden deneyebilir. Sahip olunmayan modül denemesi Laboratuvar Lisansı kapsamındadır.

Bu bağlantı S3 geliştirme ortamında açıktır. [Sunucu](../../server/app/main.py) · [Etkinlikler](../../client/src/liveops/event-view.js)
