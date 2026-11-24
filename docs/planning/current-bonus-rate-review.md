# Savaş bonus Akım'ı — 3 saniyelik akış adayı / 19 Kasım 2026

Kullanıcı, bonusu kaldırmadan verilme hızını sınırlayan adayı denemeyi istedi.
Bu çalışma çevrimdışı karşılaştırmadır. Uygulama/sunucu kaynak kuralı, canlı
veri, donmuş S1, sürüm numarası veya AAB değiştirilmez. Kart ve sürüm yayın
kapıları bu deneyle açılmaz. [Önceki kök neden incelemesi](long-battle-investigation.md)
aynı hedef/gelir döngüsünü ve eşik pilotlarını açıklar.

**Güncel çalışma yönü:** Mevcut beklemesiz bonus korunur; bu aday ve 2,5 saniye
karşılığı yayına alınmaz. Aşağıdaki koşullu etkinleşme önerisi deney geçmişidir,
aktif sonraki iş değildir. [Sürüm kapsamı](release-250-design-and-production.md).

## Denenen sözleşme

| Kural | Aday |
| --- | --- |
| Başlangıç / depo | 7 /12 Akım |
| Pasif gelir | 3 saniyede +1 |
| Bonus hakkı | 100 yeni saldırı CAN hasarı +50 yeni savunma CAN kaybı |
| İlk uygun bonus | Hemen +1 |
| Sonraki bonuslar | Oyuncu başına en erken 3 saniyede +1 |
| Aynı anda birkaç hak | Bir tanesi ödenir; fazla ilerleme iki mevcut bankada korunur |
| Depo dolması | Mevcut kural: iki banka temizlenir; bonus zamanı sıfırlanmaz |
| Sessiz adım | Önceden kazanılmış yeterli ilerleme varsa süre dolunca ödenebilir |
| Uzun boşluk | Geçen süre için toplu bonus verilmez |

Sınır yalnız `damage_exchange` bonusundadır. Mevcut çekirdek yeteneğinin
istisnai Akım ödülü ayrıca korunur; bütün kaynaklar için toplam 40/dakika
iddiası yoktur. Pasif +bonusun teorik tavanı 20+20/dakikadır; gerçek gelir
hasar şartlarına ve depo doluluğuna bağlıdır. Hesap cüzdanındaki kredi/Akı,
gerçek para, yeni kaynak veya yeni oyuncu ödülü eklenmez.

Saat duvar saati değil, sunucunun savaş zamanıdır. Her oyuncunun saati
bağımsızdır. Sadece beklemek hasar hakkı üretmez; iki bankanın da dolması
gerekir. Zamanlaması geldi diye fazladan hasar veya çekirdek hedefi oluşmaz.
Hedef, yerleşim, CAN, hasar, onarım ve çekirdek güçleri aynı kalır.

## Karşılaştırma kapsamı

**Geç müdahale:** Daha önce seçilmiş dokuz uzun seviye 15 senaryosu. Her biri
mevcut kural ve aday ile tekrar oynatılır: 18 koşu. İlk 600 sn olay hash'leri
aynıdır. 600 sn'den sonra aday devreye girer; eski protokoldeki gibi bütün
kollarda AFK kontrolü kapatılır. Temel satır eski kayıtla birebir eşleşir.
Bu kol birikmiş uzun savaşın çözülmesini ölçer; başlangıç dengesi değildir.
[Ham geç müdahale raporu](current-bonus-rate-late-v1.json).

**Maçın başından:** 118 eşleştirme /236 koşu, kural ilk adımdan itibaren geçerli.
İki kolda da gerçek 30 sn cap-idle AFK kuralı bütün maç boyunca açıktır.

- 54 koruma stresi: üç destek düzeni × aday/Darbe/Ray × seviye 1/9/15 × iki taraf.
  Rakipler önceki dokuz zorlayıcı örneğin delici veya Tekrarlayıcı destesidir;
  bütün destek/rakip çaprazlarının tarandığı iddia edilmez.
- 48 çeşitlilik örneği: sekiz eski deste eşleşmesi × üç seviye × iki taraf.
  Girdi destelerinin birleşimi bütün 24 mevcut kartı kapsar; yedi çekirdek
  eşleşmelere dağıtılır. Yediye yedi çekirdek çaprazı değildir.
- 16 tam yetenek örneği: aynı sekiz deste eşleşmesi, seviye 15/iki taraf,
  modüllerde bütün uygun eşikler güç dalı, çekirdeklerde üç eşikte aynı
  energy veya charge yolu. Karma yetenek yollarının tamamı değildir.

[Ham maç başı raporu](current-bonus-rate-fresh-v1.json). Aynı çiftte maç
kimliği/tohum, desteler, taraf ataması, seviye, yetenekler ve kaynak bedeli
korunur. Sabit mevcut AI kullanılır; insanlar için kazanma oranı çıkartılmaz.
Taraf kontrolünde test edilen deste ve çekirdek birlikte taşınır.
Sadece süre kısaldı diye savunma dengesinin korunduğu kabul edilmez.

Her koşuda gözlem sınırı 900 sn'dir. Buraya gelen maç sonuçlanmamış sayılır;
oyuna süreyle galip/mağlup ilanı eklenmez. Gözlenen medyanlar bu 900 sn
değerlerini içerir; sansürlenmiş maçların gerçek bitiş süresi bilinmez.
Çekirdeğe ilk hasar gelmeyen satırlarda gözlem değeri 900 sn olarak raporlanır.

Profiller sentetik tam sahipliktir. Modül yükseltme/yetenek kredi, Akı ve
karta bağlı parça maliyetleri gerçek fonksiyondan kaydedilir; çift içinde
eşittir. Çekirdek bedelleri çift içinde ortak olup modül defterine dahil
değildir. Belirli sürede bu seviyeye ulaşılacağı vaadi yoktur.

## Sonuç — kapanış iyileşti; denge kabulü açık

Sonraki kullanıcı isteğiyle [2,5 saniye karşılaştırması](current-bonus-rate-2500-review.md)
aynı senaryolarda ayrıca tamamlandı. Bu sayfadaki 3 saniyelik kanıt ve
değerler korunur; yeni aralık bu raporun üstüne yazılmadı.

254 koşu tamamlandı: dokuz geç müdahale çifti ve 118 maç başı çifti.
**Bu veri, 3 saniyelik sınırın uzayan savaşları azaltabildiğini gösteriyor;
koruma destelerinin dengesi korunmuş sayılmıyor.** Aday yalnız çevrimdışıdır.

### Daha önce uzamış dokuz savaş

Mevcut kuralla dokuz maç da 900 sn'de sonuçlanmadı. 600 sn'de aday açılınca
dokuzu da çekirdek imhasıyla bitti: müdahaleden 44,1–132,6 sn sonra,
medyan 87,6 sn. İlk 600 sn olaylarının hash'i aynı; normal pasif gelir,
mevcut bakiye, bankalar, kart basma hakkı ve savaş davranışı korundu.

### Maç başından bütün 118 eşleşme

| Ölçüm | Mevcut kural | 3 saniyelik aday |
| --- | ---: | ---: |
| 900 sn'ye kadar çekirdek imhasıyla biten | 68 /118 | 118 /118 |
| Gözlem sınırında sonuçlanmayan | 50 | 0 |
| Medyan gözlem süresi | 794,1 sn (13:14) | 312,8 sn (5:13) |
| Çekirdeğe ilk gerçek hasar: medyan gözlem | 749 sn | 298,75 sn |
| 10 dakikayı aşan | 73 | 11 |
| 5 dakika içinde biten | 27 | 56 |
| AFK nedeniyle biten | 0 | 0 |

50 sonuçlanmamış mevcut maçın gerçek bitiş süresi bilinmez; medyanlarda
900 sn ile yer alırlar. "Bütün maçların gerçek ortalaması" veya oyuncu
kazanma oranı hesaplanmadı. Her çiftte aynı kurulum olduğundan farklar
bu aday davranışına aittir; tek tohumlu sabit AI kapsamı dışında genellenmez.

| Grup | Çift | Mevcut /aday bitiş | Mevcut /aday medyan gözlem süresi |
| --- | ---: | ---: | ---: |
| Koruma stresi | 54 | 18 /54 | 900 /525,4 sn |
| Çeşitli eski desteler, yeteneksiz | 48 | 36 /48 | 415,9 /255,35 sn |
| Tam modül/çekirdek yetenek uçları | 16 | 14 /16 | 364,7 /163,3 sn |

Adaydaki 11 adet 10 dakikayı aşan savaşın tamamı onarım/koruma düzeninde.
En uzun aday 852,1 sn (14:12); yani kısa ve akıcı bütün maçlar hedefi henüz
sağlanmış değildir. Girdi ve gerçek yerleşim kayıtlarında 24 mevcut kartın
tamamı yer aldı; aday Geri Tepme Topu ile birlikte 25 kimlik gözlendi.

### Süre ve kazanan değişimleri

- 96 eşleşme kısaldı, ikisi aynı kaldı, 20'si uzadı. Azalan kaynak akışı
  her eşleşmeyi otomatik hızlandırmıyor.
- Her iki kolda da biten 68 eşleşmenin 18'inde kazanan değişti. Bu sabit AI
  sayımıdır; insan oyuncuların kazanma oranı değildir.
- Özellikle her iki kolda da biten dokuz onarım/koruma örneğinde test edilen
  koruma destesinin zaferi mevcutta 8, adayda 3 oldu. Beş eşleşme kazanımdan
  kayba döndü. Bunların üçü Geri Tepme Topu, ikisi Ray yuvasıdır; sorun
  yalnız yeni kartla sınırlı kabul edilmez.
- Buna karşılık sonuçlanan ortak onarımsız beş ve onarım/yansıma dört
  örneğinde test destesinin kazananı değişmedi. Sonuçlanmamış eski maçları
  kayıp sayıp 18'e karşı18 gibi bir kazanma oranı kıyası yapılmaz.
- Somut uzama: Kale/Füze, seviye9, test tarafı b eşleşmesi 128,6 sn'den
  477,1 sn'ye çıktı; kazanan aynı kaldı. Bu eşleşme yalnız sonuçlanma
  metriğiyle iyileşmiş sayılmaz.

Zamanla ağırlıklandırılmış 1 sn tahta örneklerinde ortalama yaşayan normal
birim 12,13'ten10,26'ya, saldırı birimi 8,66'dan5,74'e indi; savunma birimi
0,91'den1,15'e çıktı. Farklı bitiş süreleri örnek ağırlıklarını değiştirdiği
için bunlar yaşam süresi veya tek başına savunma gücü kanıtı değildir.
Alan daha az dolu olsa bile koruma destesinin zafer kaybı ayrıca ele alınmalı.

### Karar ve bir sonraki dar karşılaştırma

Bu aday **kapanış için etkili bir deney sonucu**, fakat doğrudan yayın
dengesi olarak kabul edilmedi. Aktif 100/50 beklemesiz bonus kuralı korunur.
Kendi CAN/onarım/hasar/hedef kurallarına veya hesap ödüllerine ayar yapılmadı.

Sonraki dar testin önceliği beş koruma kazanımı→kaybı ve 11 uzun onarım/
koruma örneğidir. Tek değişken korunarak 3 saniyelik sınırın başlangıçtan
uygulanması, yalnız uzamış çekirdek ilerlemesinde etkinleşmesiyle
karşılaştırılabilir. Örneğin 180 sn gerçek çekirdek CAN kaybı olmaması bir
**yeni test hipotezidir**; uygulanmış/onaylanmış kural değildir. Erken biten
maçları ve kısa maç temposunu koruyup döngüye müdahale etmeyi amaçlar.

Savunma kazanımı için sadece toplam birim sayısı yeterli değildir. Aynı
oyuncu/kurulum/diğer yeteneklerle insan PvP ve yeniden silah kurma kararı
incelenmeli. Son bonus zamanı için kalıcı sunucu durumu, yeniden bağlanma/
tekrar komut ve görünür bonus bekleme bilgisi kabul edilmeden üretim
entegrasyonu tamamlanmış sayılamaz. Telefon işi bitti; bu deney cihaz veya
son Android paket kabulü olarak kaydedilmedi.

## Tekrar üretim ve doğrulama

```text
python -m unittest tools.tests.test_current_bonus_rate_candidate
python tools/probe_current_bonus_rate.py --phase late --write
python tools/probe_current_bonus_rate.py --phase fresh --write
python tools/check_current_bonus_rate.py
python -m unittest tools.tests.test_current_bonus_rate_report
```

Deney kancaları yalnız tools/current_bonus_rate_candidate.py içindedir;
üretim oyun kodu bu dosyayı içe aktarmaz. Koşu bitince kancalar geri kapatılır.
Kaynak hash'leri başta/sonda kontrol edilir. Denetleyici eşleşmeleri, kaynak
defterini, gerçek ödemeler ile aday günlüğünün eşitliğini ve her oyuncuda
ödemeler arasında en az 3000 ms bulunduğunu doğrular. Geç müdahalede ilk 600 sn
değişemez; maç başı deneyinde AFK kapatılması reddedilir.

Gerçek entegrasyon gerekirse son bonus zamanı maçın sunucu durumunda
tutulmalı; yeniden bağlanma, snapshot, tekrar komut veya depo doldurup
boşaltma ile sıfırlanamamalı. Kendi CAN, onarılmış CAN, kalkan/Faz ve taşan
hasarın yeni gelir sayılmaması korunmalı. Bu deney son Android/insan PvP
kabulünün yerine geçmez.

Son yerel doğrulama: 54 araç/plan testi, 66 ilgili motor testi, yeni 254 koşunun
ve önceki denge/yoğunluk kanıtlarının denetimi, üç plan kontrolü ve
`git diff --check` geçti. Uzak CI veya imzalı Android paket kabulü yapılmadı.
CARD-01 `in_progress`, yeni kart `planned` ve 2.5.0 için 11 açık madde korunur.
