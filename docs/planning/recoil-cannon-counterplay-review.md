# Geri Tepme Topu — kapanış ve imza dalı incelemesi / 19 Kasım 2026

**Karar:** hedefli motor incelemesi tamamlandı; ilk aday değerleri korunur.
İnsan PvP dengesi ve son Android paket kabulü tamamlanmadığı için CARD-01
`in_progress`, kart `planned` kalır. Bu rapor kartı aktif kataloğa eklemez.
Aktif 24 modül, başlangıçtaki altı kart, yayımlanmış S1 ve canlı sunucu değişmez.

[Önceki 544 koşuluk ölçümün](recoil-cannon-balance-v2.md) iki açık sorusu
incelendi: koruma ağırlıklı savaşlar neden uzuyor ve yalnız geri tepme
azaltma seçeneğinin faydası var mı? Yeni rapor 176 ek motor koşusu içerir;
eski deneyle tohumlar/protokol aynı değildir, sonuçları tek kazanma oranında
birleştirmeyiz. Bunlar bağımsız insan maçları veya oyuncu kazanma oranı değildir.

## Deney ve kaynak sınırları

19 Kasım devamı: [uzayan savaşların ayrıntılı kök neden incelemesi](long-battle-investigation.md)
36 temel yeniden oynatma, 27 müdahale, üç uzun gözlem ve 18 kısmi gelir pilotu
içerir. İlk 900 sn'deki sonuçlanmama tek başına sonsuz maç değildir; üç örnek
aynı hedef/hasar/gelir kurallarıyla yaklaşık 20–29 dakikada bitti; bu teşhis
koşularında 600 sn sonrasında ortak AFK kontrolü kapalıydı. Yeni kanıtlar bu rapordaki
ilk 176 gözlemi veya insan kabul kapısını geriye dönük değiştirmez.

Gerçek motor, 100 ms adım, beş adımda bir mevcut AI kararı ve normal çekirdek
gücü koşulları kullanıldı. Yapay CAN, manuel nişan veya zorla bitiş eklenmedi.
900 sn yalnız gözlem sınırıdır; bu süreye gelen maç **sonuçlanmamış** sayılır.
Gerçek oyunda süre limiti yoktur. Akım tavanında uygun boş hücre varken çalışan
30 sn hareketsizlik kuralı açıktır; yalnız 12 açık kontrol koşusunda kapalıdır.

Çiftlerde maç kimliği, seviye, saha tarafı, destek/rakip ve çekirdek korunur.
Kart kimliği yerleşim hash'ini ve sonraki AI kararlarını etkiler; farklı kart
eşleşmelerinde birebir aynı yerleşim iddiası yoktur. Rakip çekirdek kanonik
yedi çekirdek listesinin üç sıra sonrasından seçilir; 49 çekirdek çaprazı değildir.

İmza deneyinde iki oyuncunun bütün uygun modül eşiklerinde güç dalı seçilir;
yalnız adayın 9. seviyede açılan imzası `power` / `resilience` değiştirilir.
Bu iki seçimin bedeli eşittir: 4.000 kazanılmış kredi, sıfır Akı. Rapor altılı
destelerin gerçek yükseltme/yetenek kredi, Akı ve karta bağlı parça defterini
ayrıca saklar. Çekirdek yükseltme/yetenek maliyetleri çift içinde ortaktır,
modül defterine dahil değildir. Profiller varsayımsal tam sahipliktir; belli
bir sürede kazanılabilirlik, ücretsiz tam seviye veya eş fiyatlı bütün
çekirdek/deste değişimleri iddiası yoktur. Gerçek para kullanılmaz.

| Eksen | Koşu | Sonuçlanan | Aday yuvasını taşıyan tarafın zaferi | Sonuçlanmayan |
| --- | ---: | ---: | ---: | ---: |
| Üç koruma desteği, aday/Darbe/Ray karşılaştırması | 36 | 7 | 7 | 29 |
| Aynı 12 aday eşleşmesinde hareketsizlik kapalı kontrolü | 12 | 3 | 3 | 9 |
| Savunma yuvasını Ray veya Füze ile değiştirme | 24 | 12 | 4 | 12 |
| Yalnız imza seçimi; seviye 9/15, üç destek, iki rakip/iki taraf | 48 | 31 | 18 | 17 |
| Yedi çekirdek, üç eşikte tamamen energy/charge yolu, iki taraf/imza | 56 | 56 | 15 | 0 |
| Toplam | 176 | 109 | 47 | 67 |

`energy` / `charge` mevcut çekirdek yetenek kimlikleridir; yeni kaynak değildir.
Son satırdaki 47 zafer, aday yerine Darbe/Ray kullanılan zaferleri de içerir;
adayın genel kazanma sayısı olarak yorumlanmaz. Medyan ve bütün olay sayaçları
[ham JSON'da](recoil-cannon-counterplay-v1.json) bulunur.

## Uzun savaş: çekirdeğe erişemeyen, yeniden kurulan ön hat

Sonuçlanmayan 67 koşunun tamamında iki çekirdek de 900 sn boyunca hiç CAN
kaybetmedi. Buna karşılık her birinde son 300 sn içinde en az 155 modül imhası
var. Motor durmuyor; ön hat çatışması sürerken çekirdeğe hasar ulaşmıyor.
İlk onarımsız örneğin son 300 sn'sinde 3.136 saldırı ve 244 imha kaydedildi;
zırh, barikat, saldırı ve destek birimleri hasar aldı, çekirdekler almadı.
Bu yüzden bulguyu yalnız onarıma veya yalnız yeni karta bağlayamayız.

| Aynı 12 koruma eşleşmesindeki kart | Sonuçlanan | 900 sn'de sonuçlanmayan |
| --- | ---: | ---: |
| Geri Tepme Topu | 3 | 9 |
| Darbe Topu | 2 | 10 |
| Ray Topu | 2 | 10 |

Adayın 12 koşusunda hareketsizlik kuralını kapatmak kazananı, süreyi ve
kaydedilen toplam sayaçları değiştirmedi. Bu örneklerde AFK kuralı kapanış
sağlamıyor; kuralı kaldırmak veya süre cezası eklemek için kanıt değildir.

İki ayrı deste cevabı denendi: onarımsız destede Zırh, onarım/yansıma
destesinde Yansıtıcı, onarım/koruma destesinde Koruma Kubbesi yerine Ray veya
Füze koyuldu; aday kart destede kaldı. Her seçenek 12 koşu içerir:

| Destek düzeni | Başlangıçtaki adayın sonuçlanan maçı /4 | Ray eklenince /4 | Füze eklenince /4 |
| --- | ---: | ---: | ---: |
| Onarımsız | 0 | 4 | 4 |
| Onarım/yansıma | 0 | 0 | 1 |
| Onarım/koruma | 3 | 2 | 1 |

Onarımsız destede iki değişim de dört savaşı bitirdi, fakat aday taraf dört
maçı da kaybetti. **Bitirmek, kazandırmak değildir.** Onarım/yansıma örneğinde
yeni saldırı eklemek de çoğunlukla yeterli olmadı. Bu seçenekler oyuncuya
garantili çözüm diye sunulmaz; savunma-saldırı tercihi ve otomatik yerleşimin
etkisini gösteren sınırlı AI örnekleridir.

## İzole imza: hasar ile daha yavaş aşınma arasındaki tercih

Diğer eşikler güçte sabitken gerçek kart değerleri:

| Seviye | Ortak CAN / çevrim | Ağır Atış hasarı / kendi bedeli | Yumuşak Kızak hasarı / kendi bedeli |
| --- | --- | --- | --- |
| 9 | 328 /3 sn | 78,94 /22 CAN | 70,48 /16 CAN |
| 15 | 416 /2,88 sn | 105,88 /28 CAN | 94,53 /21 CAN |

Yuvarlama mevcut motor kuralıdır; yüzde azaltma son tam CAN değerinde farklı
oran görünebilir. Yumuşak Kızak hasarı azaltmaz; seçilmediği için Ağır Atış'ın
ek yüzde 12 hasarı alınmaz. 1 CAN tabanı, EMP ve rakip tarafından normal
imha sözleşmeleri değişmez.

48 koşuluk imza grubunda güç 24 maçın 12'sini, dayanıklılık altısını kazandı;
sonuçlanmayanlar sırasıyla 6 ve 11. Eşleştirilmiş 24 senaryonun dokuzunda
yalnız güç, üçünde yalnız dayanıklılık kazandı; üçünde ikisi de kazandı,
dokuzunda ikisi de kazanmadı. Son grup kayıp ve sonuçlanmamış maç içerebilir.

Dayanıklılığın tek kazandığı üç somut senaryo:

- Kontrol desteği / Tekrarlayıcı rakip / seviye15 / saha b: 151,8 sn zafer;
  güç karşılığı 433,9 sn'de kaybetti.
- Onarımsız / Tekrarlayıcı / seviye15 / saha a: 728,3 sn zafer;
  güç karşılığı 900 sn'de sonuçlanmadı.
- Onarım/koruma / Tekrarlayıcı / seviye9 / saha a: 801,6 sn zafer;
  güç karşılığı 900 sn'de sonuçlanmadı.

Bu üç örnek dalın her durumda gereksiz olduğu iddiasını çürütür; eşit güçlü
veya dengeli olduğunu kanıtlamaz. Toplam atış/onarım/hasar karşılaştırmaları
farklı maç uzunluklarından etkilenir; salt toplamdan verim veya yaşam süresi
avantajı çıkarılmaz. İmha edilen örneklerin ömürleri yaşayanları dışarıda
bıraktığı için genel hayatta kalma süresi diye kullanılmaz.

Tam çekirdek yolları grubunda güç 28 maçın 10'unu, dayanıklılık beşini kazandı;
28 çiftin beşinde yalnız güç, beşinde ikisi de kazandı, 18'inde ikisi de
kaybetti. Bütün maçlar çekirdek imhasıyla sonuçlandı. Bu grup kontrol desteği,
tek rakip ve seviye15 ile sınırlıdır; tüm koruma/çekirdek/yetenek çaprazları
bitmiş sayılmaz. Energy/charge uçları karma sekiz çekirdek yolunun tamamı değildir.

## Kalan kabul işi ve uygulama kararı

- [x] Eski kartlarda da kapanış ölçümü; gerçek AFK kuralı ve kapalı kontrolü.
- [x] Mevcut saldırı kartlarıyla deste değişimi ve çekirdek hasarı takibi.
- [x] Yalnız imza değişen eş maliyetli çiftler; seviye9/15 ve tam çekirdek uçları.
- [x] Tekrar üretilebilir ham rapor, kaynak hash'i, bozulma regresyonları.
- [ ] Gerçek insan PvP: eş bütçeli Arena3 örneği ve aynı oyuncularla taraf
  değişimi; karar verilebilirlik, EMP/Faz/kalkan ve 1 CAN okuması.
- [ ] Özellikle onarım/yansıma kapanışı: savunma/çekirdek zamanı değiştirildiğinde
  oyuncunun cevabı anlaşılır ve uygulanabilir mi? Sonuçlanmayanı zafer sayma.
- [ ] İmza tercihini aynı oyuncu/deste/seviye/diğer dallar korunarak deneme;
  güç baskısı ile aşınma azaltmanın gözle görülür tercih oluşturması.
- [ ] Gerekirse daraltılmış koruma + çekirdek karma yolu stres takibi;
  sayısal ayar yapılırsa ilgili motor ve sunum kanıtlarını yeniden üretme.
- [ ] Son imzalı Android pakette kurulum/güncelleme, ses ve arka plan kabulü.

Bu kademede hasar, CAN, Akım, onarım, hedefleme, maç süresi veya kaynak kuralı
değiştirilmedi. Yalnız zafer toplamından otomatik güçlendirme/zayıflatma
yapılmaz. Eski kartlarda da bulunan kapanış bulgusu ayrı takip edilir; yeni
kartın kabulü kapanış ve insan karşı oyunu netleşmeden verilmez.
Kullanıcının telefon işi bitti; bu rapor yeni cihaz denemesi yapılmış gibi
işaretlenmez. Önceki yön/ses onayı [sunum kaydında](recoil-cannon-density-acceptance.md)
aynı kapsamda korunur.

## Tekrar üretim

```text
python tools/recoil_counterplay_review.py --write
python tools/check_recoil_counterplay_review.py
python -m unittest tools.tests.test_recoil_counterplay_review
```

Üretici yalnız geçici çevrimdışı aday kataloğunu kullanır ve geri kapatır;
canlı veritabanı veya oyuncu hesabına yazmaz. `--limit 1` hızlı teşhistir,
kalıcı kanıtı güncellemez. Denetleyici kapsam/kaynak, imza izolasyonu, gerçek
maliyet, kazanan/çekirdek tutarlılığı ve tam gözlem sınırını doğrular.
`release_accepted` ve `human_win_rate` bayraklarının açılmasını reddeder.
