# BALANCE-01 · 2.5.0 denge kanıtı

19 Kasım 2026. `module-balance-250-v1.json`, gerçek oyun motoruyla 36
kontrollü AI denemesini ve bütün girdilerin SHA-256 değerlerini saklar.
Arena 3/6/9, rakibe göre seviye farkı −2/0/+2, iki taraf ve Geri Tepme
Topu/Darbe Topu eşlenikleri eksiksizdir. Desteler arena erişimine uygundur.
Çekirdek seviyeleri eşittir; temel modül seviyesi6'dır.

Bu küçük, önceden belirlenmiş matris tanısal karşılaştırmadır. Oyuncu
popülasyonunu, serbest deste seçimini veya insan karşı oyununu temsil etmez.
İnsan kazanma/seçilme oranı `null`, insan PvP durumu `no_data` kalır.
Tekrarlı gözlem, eksik matris, değiştirilmiş kaynak ve sahte yayın kabulü
negatif doğrulamalarda reddedilir; araç testi3 PASS.

Önceki544 maçlık denge ve176 maçlık karşı oyun raporları ayrı kanıttır;
kaynak hash'leri yeniden doğrulandı. Bu sayılar yeni36 denemeye eklenerek
tek homojen örneklem gibi sunulmaz. Uzayan savaş incelemesi ve bekleme
deneyleri arşivdir: mevcut100/50 hasar bonusu beklemesiz kalır.

`python tools/report_module_balance.py` raporu kaynak ve kapsam bakımından
kontrol eder. Yeni deney üretimi açıkça `--write` gerektirir. Bu komut
sunucuya, oyuncu bakiyesine veya modül yayın manifestine yazmaz.

CARD-01 insan PvP karşı oyun kabulü ve nihai native paket açık olduğu için
BALANCE-01 `in_progress` kalır. Müzik dengesi ayrı test APK'sında hoparlör ve
kulaklıkla kabul edildi; sonraki yaşam döngüsü kodunun cihaz tekrarı bekler. Modülün
`planned` kaydı bu raporla yayımlanmış sayılmaz.

İki gerçek istemcinin otomatik PvP kontrolü ayrıca tamamlandı (masaüstü/
Android Chrome2 PASS). Aşınma olayları iki tarafta aynı; kopuş/yeniden
bağlantı tekrar üretmedi, normal Lazer karşı saldırısı topu yok etti ve
pes sonucunda aynı kazanan görüldü. `recoil-cannon-pvp-250-v1.json` origin
alanı automated_pvp kalır; bağımsız insan maçı veya seçim oranı değildir.

`python tools/report_recoil_pvp.py` iki istemcinin kaynaklarını, olay sırasını,
yeniden bağlantıyı, sonuç uzlaşmasını ve 1CAN alt sınırını doğrular. Düşman
hasarından sonra kalan CAN16'dan azsa gerçek aşınma yalnız 1CAN kalacak kadar
olur; istenen bedel16 olarak korunur. Eski kaynak, yinelenen olay, ölüm sonrası
atış ve insan/yayın kabulüne dönüştürülmüş kayıtlar reddedilir.
