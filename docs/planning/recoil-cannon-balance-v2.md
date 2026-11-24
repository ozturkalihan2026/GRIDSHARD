# Geri Tepme Topu — geniş motor dengesi / 18 Kasım 2026

Bu kademe CARD-01'in çevrimdışı denge kanıtıdır. Sabit AI desteleri insan
oyuncuların kazanma oranı değildir; kartın yayın kabulü ayrıca yapılır.
Aktif 24 modül, yayımlanmış S1, oyuncu bakiyeleri ve sürüm değişmez.

## Deney düzeni

Ana matriste 218 eşleştirilmiş senaryo / 436 maç; nadir referans kontrolünde
54 senaryo / 108 maç vardır. Toplam 544 maç aynı gerçek savaş motorunu,
100 ms adımı, beş adımda bir AI kararını ve 900 saniye gözlem sınırını kullanır.
Süre dolarsa bitmiş maç sayılmaz; sonuç raporda ayrıca yer alır.
Bu 544 motor koşusu bağımsız 544 istatistik örneği değildir: nadir kontroldeki
54 aday senaryosu ana matristen tekrar çalıştırılır. Bu 54 tekrarın bütün
kaydedilmiş aday sonuçları birebir aynıdır; test bunu ayrıca doğrular.

| Eksen | Ana matriste maç | Kapsam |
| --- | ---: | --- |
| Çekirdekler | 112 | Yedi çekirdek, seviye 1/15, iki tohum, iki saha tarafı |
| Deste sinerjileri | 160 | Kontrol, onarımsız, onarım/koruma, hız/güçlendirme, onarım/yansıma; dört eski rakip deste, iki tohum/iki taraf |
| Modül yetenekleri | 128 | Seviye 15'te dört eşikteki 16 dal birleşimi; delici ve Kuantum/Faz destelerine karşı iki taraf |
| Ortak kaynak bütçesi | 36 | Üç kredi/parça senaryosu, üç eski deste, iki taraf |

Ana referans Darbe Topu'dur: sıradan, 3 Akım. İkinci kontrol Ray Topu'dur:
nadir, Arena3, 4 Akım; edinim/yükseltme fiyatları Geri Tepme Topu ile aynıdır.
Ray kontrolü yedi çekirdekte iki seviye/iki tarafı, bütün bütçe örneklerini
ve onarım/koruma ile hız/güçlendirme stres destelerini kapsar.

Her çiftte rakip, çekirdek ataması, maç kimliği, tohum, seviye ve saha tarafı
korunur; yalnız test edilen kart yuvası değişir. Kart kimliğini kullanan
mevcut yerleşim hash'i ve AI tercihleri nedeniyle iki maçın yerleşimlerinin
birebir aynı olduğu iddia edilmez. Saha tarafı değişince test edilen çekirdek
kendi destesiyle taşınır. Çekirdek güçleri gerçek AI koşuluyla kullanılır;
çekirdek yetenekleri satın alınmaz. Normal destek/rakip kartlarına yetenek
verilmez; 16 dal deneyi yalnız değiştirilen saldırı kartına uygulanır.

## Kaynak bütçesi ve edinim sınırı

Kredi girdileri ECON-01'in 28 günlük aday kaynak raporundan okunur; garanti
gelir değildir. Aşağıdaki karta bağlı parça stokları **sentetik hassasiyet
girdileridir**; giriş yapan oyuncuya bu parçaların verildiği veya bu sürede
düştüğü söylenmez. Mevcut gerçek sandık/ilerleme örnekleri ayrıca
[ECON-01 raporunda](free-economy-250-progression-report.md) yer alır.

| Ortak kredi cüzdanı | Her sıradan karta parça | Her nadir karta parça | Geri Tepme Topu seviyesi | Altılı destenin kredi harcaması | Kalan kredi |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5.356 | 24 | 12 | 3 | 4.500 | 856 |
| 19.274 | 72 | 36 | 5 | 12.300 | 6.974 |
| 33.072 | 144 | 72 | 6 | 19.800 | 13.272 |

Harcama aynı cüzdandan altı karta sırayla yapılır; fiyatlar doğrudan
`rarity_upgrade_cost` kaynağından gelir. Parçalar başka karttan aktarılamaz.
Bu örneklerde destansı/efsanevi parça stoğu sıfırdır. Akı ve yetenek harcaması
yoktur; iki tarafın çekirdeği sabit 4. seviyedir ve bu modül cüzdanından
ayrı tutulur. En yüksek seviyeli deneyler ayrıca varsayımsal tam gelişmiş
oyuncudur; bu bütçelerle seviye 15'e ulaşıldığı iddia edilmez.

Savaş deneyleri destelerin sahip olunduğunu varsayar; arena açma veya yeni
hesap kupa yolculuğu simülasyonu değildir. Yeni kartın Arena3/600 zirvede
ücretsiz kalıcı sahipliği ayrı [edinim kabulüyle](recoil-cannon-free-acquisition-acceptance.md)
doğrulanır. Gerçek para, reklam geliri, yeni kaynak veya ücretsiz tam seviye
kart verilmez. Yetenek deneyinde Darbe'nin dört dalı 15.000 kredi/1.000 Akı,
adayınki 36.000 kredi/3.000 Akı tutar; bu deney kaynak eşitliği iddiası taşımaz.
Ray kontrolünün yükseltme fiyatları adayla aynıdır, yetenek alınmaz.

## Ana matris sonucu ve karar

Tabloda her satırın aday ve referans sütunları ayrı maçları gösterir.
Örneğin 56 eşleştirme, 56 aday +56 referans maçı demektir. Gözlem sınırına
ulaşan maçlar zafer sütunlarına yazılmaz.

| Eksen | Eşleştirme | Aday zaferi | Darbe zaferi | Aday /Darbe sonuçlanmayan |
| --- | ---: | ---: | ---: | ---: |
| Çekirdekler | 56 | 23 | 4 | 0 /0 |
| Sinerjiler | 80 | 20 | 24 | 26 /28 |
| Yetenekler | 64 | 27 | 27 | 0 /0 |
| Ortak bütçe | 18 | 6 | 0 | 0 /0 |
| Toplam | 218 | 76 | 55 | 26 /28 |

Adayın medyan süresi 373,95 sn, Darbe'nin 411,3 sn oldu. Medyanlara 900 sn
gözlem sınırına ulaşan maçlar da dahildir. Sinerji grubunda aday her destede
daha çok kazanmıyor; özellikle bazı kontrol/hız örneklerinde eski kart
avantajlı. Onarımsız ve farklı koruma tipleri tek bir toplam zafer oranıyla
değerlendirilmemelidir.

Adayda sonuçlanmayan 26 maçın 12'si onarım/yansıma, 10'u onarımsız ama
zırh/barikat içeren, 4'ü onarım/koruma destesidir. Örneğin onarımsız deste
hem delici hem Kuantum/Faz rakibine karşı dört örneğin dördünde 900 sn'ye
ulaştı; eski Darbe referansı da aynı örneklerde sınırı gördü. Bu, yalnız
yeni karta atfedilebilecek bir hata kanıtı değildir; savunma ağırlıklı
destelerin kapanışı için yayın öncesi açık bulgudur.

2.203 aday yerleşiminden 1.715'i rakip tarafından imha edildi. 93.040 atış,
1.996.671 kendi CAN bedeli, 1.604.857 alınan onarım ve sıfır CAN alt sınır
ihlali kaydedildi. 18.389 atış 1 CAN'da bitti; bunların 13.661'inde kendi
bedel zaten sıfırdı. Bunlar çoğunlukla uzun stres maçlarının katkısını da
içeren olay toplamlarıdır; bağımsız oyuncu davranışı sayılmaz. 1 CAN'da
ateşe devam etmek mevcut sözleşmedir, fakat savunma altında bunun oyuncu
tarafından anlaşılması ve karşılanabilmesi insan kabulünde sınanır.

16 yetenek birleşiminde seviye15 değerleri CAN416–495, hasar86,58–105,88,
bedel21/28 ve çevrim2,88/3 sn aralığındadır. Tam güç dalı dört örneğin
üçünü, tam dayanıklılık dalı sıfırını kazandı. Örnekler yalnız iki rakip ve
iki saha tarafıdır; bundan genel oyuncu dal tercihi sonucu çıkarılmaz.
Dayanıklılık/geri tepme azaltma dalının pratik değeri insan kabulünde
özellikle incelenecek; bütün dallar için denge onayı verilmiş sayılmaz.

**Karar:** geniş motor/bütçe ölçümü ve tekrar üretilebilir kanıt tamamlandı.
Bu veriyle otomatik sayı değişimi yapılmadı; ilk aday değerleri insan
denemesine taşınır. Nihai denge ve karşı oyun kapısı açık bulgular nedeniyle
kapalıdır. Mevcut kartları veya yayımlanmış sezonu etkileyen süre baskısı,
yapay maç sonlandırma veya kaynak değişikliği eklenmedi.

## Nadir referans bulgusu

54 aday maçında test destesi 21, eşleştirilmiş 54 Ray maçında 6 zafer aldı.
Adayda bir, Ray'da üç maç 900 saniyede sonuçlanmadı. Bunlar zafer sayılmaz;
gözlem süresi dolması, savaşın hiçbir zaman bitmeyeceği anlamına gelmez.
Adayın medyan süresi 369,1 sn, Ray'ınki 413,1 sn oldu.

400 aday yerleşiminin 295'i düşman tarafından imha edildi. 20.228 atışta
475.761 kendi CAN bedeli ve 412.538 alınan onarım kaydedildi. 158 atış,
1 CAN tabanı nedeniyle sıfır kendi bedelle yapıldı; alt sınır ihlali yoktu.
Onarım, gerçek kaybı geri doldurur; onun varlığı veya atış sayısı kendi
CAN kaybını düşman hasarına/Akım gelirine dönüştürmez. Bu muhasebe ayrıca
motor regresyonlarında doğrulanır.

Uzayan dört eşleştirme onarım/koruma desteğine aittir; gözlem sınırı eski
Ray kartında da görülür. Buna rağmen adayın daha fazla kazandığı bu örnek
yayın onayı için yeterli değildir. Bu kademede 4 Akım /240 CAN /50 hasar /
3 sn /16 kendi CAN bedeli değiştirilmez. Oyuncu denemesi ve onarım ağırlıklı
son oyunların kapanışı kabul edilmeden nihai denge onayı verilmez.

İnsan kabulünde önce eş bütçeli Arena3 örneği, sonra onarımsız/onarım-hız/
onarım-koruma desteleri denenir. EMP'nin gerçek atışı durdurması, Faz ve
kalkanın gelen hasarı karşılaması, aşınan silahın düşman tarafından imhası
ve çekirdek gücünün zamanlaması oyuncu gözüyle değerlendirilir. Modülün
otomatik yerleşim/hedefleme sözleşmesi korunur; manuel nişan varsayılmaz.

## Tekrar üretim ve kanıt denetimi

```
python tools/balance_recoil_cannon.py --write
python tools/balance_recoil_rare_reference.py
python tools/check_recoil_balance.py
python -m unittest tools.tests.test_recoil_balance tools.tests.test_recoil_balance_report
```

Tam maç sonuçları [ana JSON](recoil-cannon-balance-v2.json) ve
[nadir referans JSON](recoil-cannon-rare-reference-v1.json) içindedir. Atış,
gerçek hasar, kendi CAN bedeli, onarım, 1 CAN'da atış, imha ve Akım bilgileri
ayrı tutulur. Kendi CAN kaybı bir rakip hasarı olarak toplanmaz.
Denetleyici kapsamı, özet hesabını, her kartın gerçek fiyatlı bütçe defterini,
atış/geri tepme eşitliğini ve kaynak hash'lerini doğrular; Git LF/CRLF
farkına izin verir. Rapor hiçbir zaman yayın kapısını açmaz.

## Açık yayın kabulleri

19 Kasım devamı: [176 ek koşuluk hedefli inceleme](recoil-cannon-counterplay-review.md)
gerçek AFK kuralını, eski kartlarda kapanışı, deste cevabını ve yalnız imza
değişimini ölçer. Tam çekirdek yetenek uçları sınandı; bütün karma destek/
çekirdek/yetenek çaprazları sınanmış sayılmaz. İlk aday sayıları korundu.
[TR/EN koleksiyon kabulü](recoil-cannon-collection-acceptance.md) ve
[yoğun savaş/yön/Chrome ses kademesi](recoil-cannon-density-acceptance.md)
tamamlandı; bunlar bu ilk rapordan sonraki kanıtlardır.

İnsan karşı oyun denemesi, koruma ağırlıklı kapanış/dayanıklılık dalı kabulü
ve imzalı son Android paket kabulü açık kalır.
Tek AI teşhisi bütün kombinasyonların dengeli olduğunu kanıtlamaz.
CARD-01 `in_progress`, yeni kart `planned` kalır. Yayınlı S1 değiştirilmez;
S2 ve 2.5.0 geçişi mevcut kapanış/ödül/yayın kapılarına bağlıdır.
