# Geri Tepme Topu — yoğun savaş, yön ve ses kabulü

18 Kasım 2026. CARD-01'in sunum kademesi; kart hâlâ `planned` ve yayın
kapısı kapalıdır. Aktif24/başlangıç6, S1, sunucu yayını ve AAB değişmez.

## Yoğun sahne

Atılabilir loopback fixture'ı her devrede bir çekirdek ve14 modül kurar:
iki taraf toplam30 birim ve12 Geri Tepme Topu. Her tarafın altı kartlık
havuzu korunur. Dayanıklılıklar yalnız yük ölçümünde sahnenin erken
dağılmaması için artırılır; bu deney normal CAN veya savaş dengesi kanıtı
değildir. Atışlar, isabetler, kesinti, kendi CAN ve onarım olayları gerçek
motor yolundan gelir; DOM'a resim kopyalayarak nüfus sayısı artırılmaz.

`recoil-density-audit.js` gerçek renderer/audio sahiplerinin yöntemlerini
gözlemler; davranış, zaman veya bütçe değerini değiştirmez. Ölçülenler:

- 30 kart/30 CAN göstergesi/12 yönlü aday görseli; tek tuval ve yatay taşma.
- En çok24 SVG efekti ve30 hareket kaydı; parçacık/ring/beam/shot/arc/timer
  kuyrukları mevcut yüksek grafik tavanları520/64/48/96/64/1024 içinde.
- Rutin ses başlatma kuyruğu420 ms penceresinde en çok3; ses sınırları,
  müzik kanalları, ses dosyaları ve kazançlar artırılmaz.
- Cihaz başına zorunlu `offsetWidth` okuması yok. Metot süresi ve kare
  aralığı raporlanır; masaüstü/öykünme ölçümü bir telefon FPS garantisi
  gibi sunulmaz.

Toplu imha gerçek `module_damaged/module_destroyed` olaylarıyla yapılır.
İlk fixture denemesinde yalnız sözlükten silmek oyuncu tarafındaki eski
kartları temizlemiyordu; fixture gerçek olay sözleşmesine geçirildi.
2,5 sn sonra saldırı efektleri, hareketler, mermiler ve zamanlayıcılar
boşalır. Yaşayan iki çekirdeğin normal ışıkları kalabilir: en fazla30 adet,
yalnız yerçekimsiz nokta ve en çok1 sn ömür. Bunlar sızıntı sayılmaz;
diğer saldırı kuyruklarının sıfırlanması zorunludur.

## Yön ve geri tepme

Sekiz boyalı yön zaten aynı art registry/muzzle hesabına bağlıdır; resimler
CSS ile döndürülmez veya aynalanmaz. Hedef sabitse sürekli kendi etrafında
dönmesi beklenmez; gerçek hedef değişince uygun yön karesi seçilir.
Testte ayrı hedef kimlikleri ve sabit kaynak yuvası kullanılır; rastgele
ilk yerleşimin etkisi azaltılır. Dar portrede iki hedef yine aynı45°
diliminde kalabilir: test gereksiz dönüş zorlamak yerine seçilen resmin
gerçek zemin projeksiyonuna ve4° yön kararlılığı payına uyumunu ölçer.
Bu yerleşim kontrolü yalnız QA içindir; oyuna manuel nişan eklenmez.

Kullanıcı telefonda hareketsiz atış bildirdi. İlk incelemede bitmiş oturum,
ardından otomatik düşürülmüş düşük grafik gözlendi. Düşük grafik ve
azaltılmış hareket tercihi geri tepmeyi bilinçli kapatır; bu davranış korunur.
Yerel QA sekmeleri tek oturuma indirildi, öne alındı ve yalnız atılabilir
profilin grafik tercihi açıkça Yüksek seçildi.

Üst kızağın atım mesafesi aday için iki kat belirginleştirildi (yerel
yatay/dikey en çok%8/%4). Kaide sabittir.170 ms'lik çalışma fazının240 ms
CSS geri tepmesini erken kesmesi giderildi; adayın sunum çalışma süresi
280 ms olur. Sunucunun3 sn atış çevrimi, hasar, bedel veya ekonomi değişmez.
Diğer modüllerin sunum süreleri ve atım katsayıları korunur.

Önceki45 sn'lik demo bitişi, durup izleyen oyuncunun Akım tavanında AFK
kuralına takılmasıydı. Yalnız kontrollü QA motorunda bu kural kapatıldı;
normal oyunda sürer. Bot kimliği korunup yalnız karar zamanı ertelenir.
Tarayıcı kabulü yön değişiminin yanında46 sn'den sonra da bağlantının ve
atış sahnesinin çalışmasını kontrol eder.

## Fiziksel telefon ve oyuncu onayı

USB'deki25113PN0EG modelinde **Android Chrome /yerel geliştirme kaynağı**
çalıştırıldı. Bu bir kurulu/son paket WebView kabulü değildir. Fiziksel
yoğun sahne tabanı30 kart/12 aday/30 CAN/tek tuval, en çok3 rutin ses ve
imha sonrası temizliği geçti. Bu zamanlama tabanı son geri tepme görsel
ayarı öncesindendir; son ayardan sonra aynı fiziksel performansın yeniden
ölçüldüğü iddia edilmez. Son ayarlı yön/ses denemesi ayrı yapıldı.

Son hareket örneğinde Yüksek grafik, hareket azaltma kapalı; `aim/work/
recover/rest` fazları ve28 hareketli kare kaydedildi. Yerel menüyle tek
hedef, hedef solda/sağda, EMP, Faz, aşınma ve karşı ateş tekrar edilebilir.
Normal düşman Lazer atışı1 CAN'daki adayı gerçekten yok eder; imhadan sonra
yeni atış sesi üretilmez. Bu motor/arayüz karşı oyun kanıtıdır; insan PvP
denge veya yetenek dalı tercih kabulü yerine geçmez.

Kullanıcı yön ve sesi onayladı: “tamam yönler ve ses tamam olmuş telefonda
işimiz bitti kapat ve devam et”. Telefon çalışması bu istekle sona erdi;
yerel telefon sunucusu ve kontrol süreci kapatıldı. Cihaz bu sırada USB'den
ayrılmıştı; cihaz tarafında sekme kapatma komutu doğrulanamadı. Tekrar
bağlama istenmedi ve gerçek oyun hesabına işlem yapılmadı.

## Tekrar üretim

```
# PowerShell; yalnız atılabilir E2E sunucusunda:
$env:GRIDSHARD_E2E_RECOIL_CANNON='1'
pnpm exec playwright test e2e/recoil-cannon-battle.spec.js --grep 'thirty real|normal enemy|target changes'
python tools/report_recoil_density.py --write
python tools/report_recoil_density.py
python -m unittest tools.tests.test_recoil_density_report
```

Kalıcı [makine raporu](recoil-cannon-density-v1.json) her tarayıcının yoğun
sahne/hareket örneğini, fiziksel tabanı, son hareket örneğini ve onayın
sınırını ayrı saklar. Yeni kaynak hash'leri yalnız güncel tarayıcı kanıtına
aittir; önceki fiziksel zamanlamayı son görsel ayarla eşitlemez.

## Son doğrulama

Son sonuçlar: Chrome3/Android3/Safari3 = **9 PASS** (4,7 dk);
`qa_reports/card01-dense-final.log`. Yoğun/karşı ateş/yön testleri aynı
son koşuda geçti; önceki fixture ve dar-yön beklentisi hatalarının olduğu
loglar son kabul yerine kullanılmaz. İstemci803, odaklı sunucu98, build15
ve araç/plan27 test PASS; import549/0. Kalıcı rapor/kaynak denetimi PASS.
Fiziksel ve öykünmüş yoğun savaş görselleri incelendi.

| Güncel tarayıcı | Yoğunluk grafik kademesi | En çok SVG efekti | Rutin ses penceresi | İmha sonrası saldırı kuyrukları |
| --- | --- | ---: | ---: | --- |
| Chrome | Yüksek | 16 | 3 | 0; yalnız13 çekirdek noktası |
| Android Chrome öykünmesi | Yüksek | 16 | 3 | 0; yalnız12 çekirdek noktası |
| Safari öykünmesi | Düşük | 11 | 3 | 0 |

Yön/geri tepme testi her tarayıcıda ayrıca açık Yüksek tercihle çalışır;
düşük grafik yük örneği hareket onayı yerine geçirilmez. Normal web build
`0989e54741b90546` içinde aday resim/ses binary'leri ve test API'si yok;
kaynak2.4.0/code15, roster24/başlangıç6/planned aynı. AAB üretilmedi.

## Kalan kapılar

[Geniş denge raporundaki](recoil-cannon-balance-v2.md) uzun koruma savaşları,
dayanıklılık dalının pratik değeri ve insan PvP karşı oyun dengesi açık.
Son paketin fiziksel Android WebView/kurulum/güncelleme/arka plan/geri dönüş
ve ses kabulü de ayrıca yapılır. Yön/ses onayı bu kapıları kendiliğinden
açmaz. CARD-01 `in_progress`;2.5.0 için11 açık madde korunur.

## 19 Kasım · önceki başarılı kaynak doğrulaması

Yeni menü/savaş müziği ve koleksiyon odak düzeltmesinin bulunduğu kaynakta
üç tarayıcıda18 senaryo tek kesintisiz koşuda PASS (7,9 dk);
`qa_reports/card01-current-final250.log`. Schema2 kalıcı rapor gerçek yeni
yoğunluk/hareket örneklerinden güncellendi; kaynak denetimi PASS. Önceki
parçalı18 kapsamı bu koşuya ayrıca eklenip36 ayrı senaryo sayılmaz.

Eski fiziksel yön/ses onayı `recoil-cannon-human-acceptance-20261118.json`
içinde değiştirilmeden arşivlidir. Son müzik kaynaklarıyla eşleşmesi false;
yeni native/dinleme veya insan PvP onayı gibi kullanılamaz. CARD-01 hâlâ
in_progress;11 özgün ana işin5’i dalda hazır,6’sının son kapıları açık.

## 19 Kasım · App yaşam döngüsü kaynaklarında hareket gözlemi

Son26 tarayıcı koşusu21 PASS/1 SKIP/4 FAIL verdi. Ses/PvP düzeltmeleri
sonrası hedefli tekrar7 PASS/1 SKIP; WebKit yön/hareket tek başına tekrarında
başarısızlık sürdü. İş evresi ve `gs-recoil-sled` animasyonu görülse de7,225sn
içinde18 kare örneği yalnız sıfır kayma yakaladı. Bu koşuda gözlenen hareket
yetersizdir; önceki başarılı dosya güncel kabul olarak kullanılmaz.

Schema3 `recoil-cannon-density-v1.json` son yoğunluk örneklerini korur ve
WebKit hareketini açıkça `motion_status=failed`, `browser_motion_accepted=false`
olarak kaydeder. Ayrı `qa250-webkit-motion-observation.json` örnekler ve kaynak
hash'lerini saklar. Rapor doğrulamasının geçmesi gözlem kaydının tutarlılığıdır;
hareket/performance kapısının geçtiği anlamına gelmez. Kalite, animasyon süresi,
FPS eşiği ve test kapsamı değiştirilmedi. macOS kapısı ayrıca bekler.

İncelenmiş ayrı Android APK'nin gerçek ses/hoparlör/kulaklık ve59,4FPS bütçe
sonucu `release250-native-review-20261119.json/md` içinde kendi hash'ine bağlıdır.
Sonradan eklenen App yaşam döngüsü kodunun cihaz tekrarı bu onaya dahil değildir.

## 20 Kasım · geciken kare düzeltmesi

Geri tepme süresi ilk uygulanan iş pozunda başlıyor. Düşük kare hızında
geciken çizim hareket süresini tüketmiyor. Tamamen bayat atışlar, yıkım
ve azaltılmış hareket kuralları korunuyor. İlgili 28 istemci testi geçti.

Masaüstü Chrome, Android Chrome öykünmesi ve Windows WebKit'te yön ve yoğun
savaş testleri 6/6 geçti. Kalıcı rapor güncel kaynakta hareketi doğruluyor.
19 Kasım başarısız gözlemi tarihsel kaynak kaydı olarak duruyor. Windows
genel kare bütçesi ve macOS WebKit kabulü ayrı kontroller.
