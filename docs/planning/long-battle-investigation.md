# Uzayan savaşların kök neden incelemesi / 19 Kasım 2026

Bu kayıt, [ilk hedefli incelemede](recoil-cannon-counterplay-review.md) görülen
çekirdeğe erişememe durumunu araştırır. Canlı kurallar, yayımlanmış S1,
oyuncu hesapları, kaynaklar ve kart sayıları değiştirilmedi.

## Kodda doğrulanan mekanizma

1. `server/app/game/combat.py::selectable_targets`, rakibin **herhangi bir
   yaşayan normal modülü** varsa çekirdeği aday listesinden tamamen çıkarır.
   Tek kalan bir onarım veya EMP de bunu yapar; yalnız savunma kartı şartı yoktur.
   Bu fiziksel yakınlık/hat görüşü kuralı değildir. Çekirdek bütün normal
   modüller temizlenince hedef olur; geçen süre bu sırayı değiştirmez.
2. Normal modüllerde sıra savunma → sabotaj → destek → enerji → saldırıdır;
   Barikat savunma sınıfında ayrıca önce gelir. Yeni savunma yerleştirilmesi,
   hâlâ yaşayan düşük öncelikli hedefin önüne geçebilir. Tek hedefli silahların
   çoğu aynı ortak seçiciyi kullanır; çekirdek güçlerinin de kendi hedef
   sözleşmeleri vardır. Her çekirdek doğrudan rakip çekirdeğe vurmaz.
3. `pressure_current.py`, aynı tarafta **100 yeni saldırı CAN hasarı +50 yeni
   savunma CAN kaybı** birikince +1 savaş içi Akım verir. Birkaç çift bir anda
   ödenebilir; ayrıca bekleme yoktur. Depo 12, başlangıç 7 ve pasif gelir 3 sn'de
   +1'dir. Bu Akım hesap cüzdanındaki Devre Kredisi veya Akı değildir.
4. Her yeni savunma kopyası kendi yeni CAN tabanına sahiptir. Yeni kopyalara
   gelen gerçek hasar yeniden haklı gelir üretir; böylece hasar alışverişi,
   kayıp kartı tekrar üretmeyi finanse edebilir. İki taraf da bunu yapınca
   çatışma sürer ama hiçbir tarafın sahası tamamen temizlenmeyebilir.
5. Normal AI düzenli kart basar, ölü kartları da içeren dönüşüm/geçmiş
   cezalarıyla destesini tekrar oynar. Bu, kart basmayan oyuncuya uygulanan
   AFK kuralından farklıdır. Sahası dolu veya yeniden kart basan tarafın
   30 sn cap-idle kuralıyla kaybetmesi beklenmez.

Onarım aynı CAN'ı tekrar tekrar Akım'a çevirmiyor: her örnekteki en düşük CAN
ayrı tutuluyor, iyileştirilmiş CAN ikinci kez gelir sayılmıyor. Faz/kalkanın
önlediği hasar, kendi CAN geri tepmesi ve taşan hasar da bu geliri üretmez.
Bu sözleşmeleri kapsayan 66 mevcut motor regresyonu geçti. Uzama, bu
muhasebe korumaları çalışırken de oluşabiliyor; ödül çoğaltma hatası olarak
etiketlenmez.

## Eşleştirilmiş deney

[Ham rapor](long-battle-investigation-v1.json), önceki raporun aynı tohum,
seviye15, çekirdek ve desteleriyle 36 temel savaşı tekrar oynatır. Gözlemci,
önceki sonucun bütün kaydedilmiş alanlarıyla eşitliğini zorunlu tutar.
Yapay CAN, yeni hedef sırası veya hasar değişikliği yoktur.

Üç destek düzeninin her birinde aday/Darbe/Ray için ilk sonuçlanmamış örnek
seçilir: dokuz **zorlayıcı seçilmiş** senaryo. Bunlarda ilk 600 sn aynı kalır,
sonra iki tarafa birden ayrı ayrı şu müdahaleler uygulanır:

- Onarımı kapatma: yeni/periodik/dönüşüm kaynaklı gerçek CAN yenilenmesi sıfır;
  kalkan, hasar, kart basımı ve pasif Akım aynı kalır.
- Savaş Akım'ını kapatma: hasar alışverişinden bonus sıfır; pasif +1/3 sn,
  mevcut bakiye, fiyatlar ve kart basımı korunur.
- Yeniden kart basımını durdurma: mevcut birimler ve çekirdek güçleri savaşır;
  yeni AI yerleşimi yapılmaz. Seçilen çekirdeklerde takviye çağrısı yoktur.

Bütün kolların AFK kontrolü 600 sn'de birlikte kapatılır; bilerek kart basmayı
durduran kolun AFK yenilgisi, savaşın çözülmesi diye sayılmaz. Temel36 maçın
eski sonuçla eşitliği bu ortak değişimin de gözlenen temel sonucu bozmadığını
kontrol eder. Bütün eşlerin ilk 600 sn olay hash'i aynı olmak zorundadır.

Ayrıca onarımsız kendi desteği /delici rakip /saha a için üç kartın temel
koşusu 1800 sn'ye uzatılır. "Onarımsız" kendi desteğini anlatır; rakip delici
destesinde Onarım vardır. Uzun koşular aynı ilk900 sn'den devam eder.
Bu düzen 36 temel +27 müdahale +3 uzun gözlem =66 koşudur; bağımsız oyuncu
örnekleri veya gerçek oyundaki uzama sıklığı değildir.

## Ölçülen sonuç ve kök neden

**Asıl bulgu, savaş içi Akım ile beslenen yeniden üretimin, modüller varken
çekirdeği tamamen hedef dışı bırakan kuralla birleşmesidir.** Onarım bazı
sonuçları etkiler fakat bu örneklerde tek başına açıklama değildir. Yeni
Geri Tepme Topu'na özgü bir davranış da değildir.

36 temel yeniden oynatmanın tamamı eski raporla eşleşti; yedisi sonuçlandı,
29'u 900 sn'de sonuçlanmadı. Sonuçlanmayan 29 maçın son 300 sn'sinde:

- İki tarafın çekirdekleri, savaş öncesi 100 ms örneklerinin **%100'ünde**
  normal modüller nedeniyle hedef dışıydı. Her bir tarafta en az yedi normal
  modül vardı; "son modül öldü ama çekirdeğe dönmedi" durumu gözlenmedi.
- 6.121 yeni yerleşim ve 6.130 imha oldu. Tahta sessizce takılmıyor;
  kayıpların yerine tekrar kart basılıyor.
- Gerçek bonus Akım 17.308, pasif Akım 2.153: gözlenen bu gelirin yaklaşık
  **%89'u bonus**. Depo tavanı ve tabanların silinmesi nedeniyle bu, teorik
  gelir oranı veya bütün oyun için sabit oran değildir.
- Ortak seçici süre örneklerinin yaklaşık %59'unda savunmayı seçti;
  gerçek saldırı CAN hasarının yaklaşık %60'ı savunma kartlarına gitti.
  Seçilen hedef değişimlerinin 2.647'sinde önceki hedef hâlâ yaşıyordu;
  yeni yüksek öncelikli kartlar hedefi geri çekebiliyor.
- 162.110 gerçek saldırı olayı ve 3.344.194 saldırı CAN hasarı var, fakat
  çekirdeğe sıfır saldırı olayı var. Çekirdekteki sıfır hasar, yalnız ses/
  animasyon veya savaşın hiç işlememesiyle açıklanamaz.

Dokuz seçilmiş uzun senaryoda aynı 600 sn durumundan sonra sonuç:

| Müdahale | 900 sn'ye kadar sonuçlanan /9 | En az bir çekirdeğe gerçek hasar ulaşan /9 |
| --- | ---: | ---: |
| Kurallar aynı | 0 | 0 |
| Yalnız CAN yenilenmesi kapalı | 2 | 3 |
| Yalnız bonus savaş Akım'ı kapalı | 9 | 9 |
| Yalnız yeniden kart basımı kapalı | 8 | 9 |

Bonus kapalıyken mevcut bakiye, pasif gelir ve kart basma hakkı korunmasına
rağmen dokuz savaş müdahaleden **35,1–72,5 sn sonra** çekirdek imhasıyla bitti.
Bu seçilmiş örneklerde bonus gelirinin uzamayı sürdürmedeki etkisi için
güçlü kontrollü kanıttır; bütün oyuncu/deste/seviyeler için sonuç değildir.
Bonusun tamamen kaldırılması bir yayın önerisi olarak kabul edilmedi.

Kart basımı kapalı kalan tek 900 sn örneğinde iki saha da temizlendi;
çekirdek CAN'ları 517/386 oldu. Son dakikalarda Rezonans gücü rakip çekirdeği
azaltmaya devam ediyordu. Bu kolu "çekirdeğe hâlâ erişilemiyor" diye saymayız;
savaş henüz gözlem sınırında bitmemişti.

### Daha uzun temel gözlem

İlk 900 sn'yi aynı şekilde geçiren üç temel maç sürdürüldü. Hedef/hasar/gelir
ve AI kuralları korundu; ortak teşhis protokolündeki AFK kontrolü kapalı kaldı:

| Kart | İlk gerçek çekirdek hasarı | Çekirdek imhası |
| --- | ---: | ---: |
| Geri Tepme Topu | 1.192 sn | 1.197,1 sn (19 dk 57,1 sn) |
| Darbe Topu | 1.562,4 sn | 1.569,1 sn (26 dk 9,1 sn) |
| Ray Topu | 1.748,5 sn | 1.757,6 sn (29 dk 17,6 sn) |

Bu yüzden 900 sn sınırına gelmeyi "sonsuz maç" veya motor kilitlenmesi diye
adlandırmayız. Bu üç örnekte ilk gerçek çekirdek hasarından sonra bitişe
yalnız 5,1–9,1 sn kaldı. Oyuncu deneyimi açısından sorun, bu ölçüde
uzun süre çekirdeğe hiç ilerleme olmamasıdır. Sonuç yalnız kendi onarımsız
destesi/delici rakip/saha a eşleşmesiyle sınırlıdır.

### Bonusu kaldırmayan iki eşik pilotu

[Ek 18 koşuluk pilot](long-battle-income-pilots-v1.json) aynı dokuz 600 sn
durumundan devam eder. Yalnız eşikler değiştirilir; mevcut bakiye ve kısmi
ilerleme korunur, bonus için bekleme eklenmez. Diğer kurallar aynı kalır.

| Yeni saldırı hasarı / savunma CAN kaybı → +1 Akım | Sonuçlanan /9 | Çekirdeğe hasar ulaşan /9 |
| --- | ---: | ---: |
| Mevcut 100 /50 | 0 | 0 |
| Aday 150 /75 | 0 | 0 |
| Aday 200 /100 | 7 | 7 |

200/100'de onarımsız/Darbe ve onarım-yansıma/Darbe örnekleri hâlâ 900 sn'ye
kadar çekirdeğe hasar vermedi. Sonuçlanan yedi maç 600 sn müdahalesinden
96,1–232,1 sn sonra bitti; bonus gelirleri devam etti. Demek ki kısmi gelir
azaltımı fayda sağlayabilir, fakat bu pilotlar güvenilir genel kapanış
çözümü sunmuyor. Bu rakamlar maçın başından uygulanmış veya yayına alınmış
değerler değildir; gerçek oyuncu denemesiyle kabul edilmedi.

## Düzeltme için önerilen sonraki kademe

Kullanıcının devam kararıyla [3 saniyelik bonus akış adayı](current-bonus-rate-review.md)
ayrı çevrimdışı deneye taşındı. Bu kayıt önceki teşhis ve eşik pilotlarının
sonucudur; yeni adayın kanıtı bağlantıdaki raporda ayrıca tutulur.

Önce maç içi bonus Akım akışını daraltan bir çevrimdışı aday sınanmalı.
İlk dar prototip: 100/50 eşiklerini ve pasif 3 sn'yi koruyup oyuncu başına
bonusun verilme hızını sınırlamak; fazla biriken ilerleme normal depo
tavanı dışında silinmemeli. Bu, mevcut V8'in **beklemesiz bonus** sözleşmesini
değiştirecek bir tasarım adayıdır; bu incelemeyle onaylanmış kural değildir.

İzlenecek sıra:

1. **Tamamlandı:** kısmi eşik pilotları kaydedildi. 150/75 yeterli olmadı;
   200/100 iki örneği çözemedi. Salt eşik yükseltimi kabul edilmedi.
2. Gerekirse bonus akış tavanını ayrı tanı kancasında dene. Sonra müdahaleyi
   600 sn'de uygulamak yerine maçın başından çalışan aday ile seviye 1/9/15,
   iki saha tarafı, eski 24 kart, saldırı/savunma/onarım desteleri ve çekirdekler
   karşılaştırılsın. Buradaki geç müdahale testi başlangıç dengesini kanıtlamaz.
3. Sadece bitiş sayısına bakma: ilk çekirdek hasarı, toplam süre, sonuçlanmayan
   savaşlar, kazanan değişimi, gerçek Akım geliri ve boş/birimsiz kalma süreleri
   birlikte değerlendirilsin. Savunma tamamen işlevsizleşmemeli; AI iyileştirmesi
   tek başına insan PvP'sindeki benzer döngünün çözümü sayılmamalı.
4. Aday kabul edilirse ekonomi kanonu, 100/50 göstergesi/gizliliği ve ilgili
   motor regresyonları birlikte güncellensin. S1'in donmuş kaynağına sessiz
   değişiklik yapılmasın; sürüm/geçiş kapısı ayrıca uygulansın.

Bu teşhisle Geri Tepme Topu'nu tek başına zayıflatmak, savunmalara doğrudan
CAN azaltımı vermek, otomatik çekirdek hasarı veya süre dolunca galip ilanı
eklemek için yeterli gerekçe yoktur. Hedef sırasını değiştirmek de bütün 24
kartın kanonunu etkiler; ilk düzeltme adımı olarak uygulanmadı.

## Ölçüm sınırı ve tekrar üretim

Mevcudiyet/hedef süresi her 100 ms'de komutlar ve gelir işlendiğinde, destek/
savaş eylemlerinden hemen önce ölçülür. Bu süre histogramı, gerçek atış
sayısı değildir; adım içindeki daha kısa açıklıkları tek başına kanıtlamaz.
Gerçek hasar, imha, onarım ve atışlar motor olaylarından ayrıca toplanır.
Gelir/harcama başlangıç 7 dahil son bakiye ile birebir uzlaştırılır.

```text
python tools/inspect_long_battles.py --write
python tools/check_long_battle_investigation.py
python tools/probe_long_battle_income.py --write
python tools/check_long_battle_income.py
python -m unittest tools.tests.test_long_battle_investigation
```

Deney canlıdan bağımsız geçici aday kataloğunda çalışır; gözlem ve müdahale
kancaları `finally` ile geri kapatılır. Kaynak dosyaları koşu başı/sonunda
hash ile denetlenir. Yeni kartın yayın kabulünü açamaz.

Son doğrulama: yeni 84 koşunun ve önceki 176/544 koşuluk kanıtların denetimi,
yoğunluk kanıtı, 43 araç/plan testi, 66 ilgili motor testi ve üç plan denetimi
geçti. Bunlar yerel kontrollerdir; uzak CI veya son imzalı Android paket
kabulü olarak işaretlenmez. CARD-01 `in_progress`, kart `planned` kalır.
