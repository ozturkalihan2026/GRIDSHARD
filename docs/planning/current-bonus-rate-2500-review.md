# Bonus Akım — 2,5 saniye karşılaştırması / 19 Kasım 2026

**Sonuç:** Bu sabit AI kümesinde 2,5 saniye, 3 saniyeye göre daha uzun
savaşlar ve koruma destesinde daha az zafer üretti. İki aday da mevcut
kuralın uzamalarını azalttı. Koruma/onarım dengesi kabul edilmedi; canlı
oyun kuralı, S1, sürüm veya AAB değiştirilmedi.

**Sonraki çalışma yönü:** Şimdilik mevcut bonus kuralı korunur; 3 sn/2,5 sn
adayları yayın kapsamına alınmaz. Koşullu 180 sn hipotezi aktif sonraki iş
olmaktan çıkarılır. Uzun savaşların stratejik tercihle ilişkisi gerçek maç
verisiyle yeniden değerlendirilebilir. Yeni kartın kendi denge kabulü açıktır.

[3 saniyelik deney](current-bonus-rate-review.md) korunur. Aynı adayın yalnız
bonus aralığı 3000→2500 ms değiştirildi. İlk bonus hemen, sonraki bonus en
erken 2,5 sn sonra gelir; artan bankalar saklanır, normal depo tavanında
temizlenir. Pasif 3 sn, başlangıç 7/depo 12, 100/50 hak koşulu, hasar/CAN/onarım,
hedef sırası, yerleşim, AI ve çekirdek güçleri aynıdır. Çekirdek yeteneğinin
ayrı Akım istisnası sınırlanmaz. Teorik bonus tavanı 20→24/dakika olsa da
gerçek gelir hak koşullarına ve depo doluluğuna bağlıdır.

## Adil karşılaştırma ve kayıt kapsamı

118 maç başı senaryosu ve dokuz geç müdahale senaryosu yeniden adayla
çalıştırıldı: **127 yeni motor koşusu**. Mevcut kuralın 127 temel satırı,
güncel kaynakları doğrulanmış önceki rapordan birebir alındı; bunlar yeni
koşu sayılmadı. 3 saniyelik sonuçlar da aynı önceki kayıttan karşılaştırılır.
Her senaryoda tohum/maç kimliği, taraf, deste, seviye, yetenek ve kaynak
bedeli aynıdır. Yeni ham dosyalar 254 eşli satır içerir, bunun 127'si tekrar
kullanılan temel satırdır. Bağımsız 254 oyuncu maçı iddiası yoktur.

Maç başı koşularında 0'dan itibaren aday açıktır; gerçek 30 sn cap-idle AFK
kuralı korunur. 54 koruma stresi, 48 eski deste çeşitliliği ve 16 tam yetenek
ucu aynı kalır: seviye 1/9/15, iki taraf, 24 mevcut kart ve yedi çekirdek.
Profiller sentetik tam sahipliktir; insan kazanma oranı veya edinim süresi
sonucu çıkarılmaz. Çekirdek maliyetleri çiftte ortak olup modül defteri
dışındadır. Modül maliyetleri gerçek fonksiyonla doğrulanır.

Gözlem sınırı 900 sn'dir; süre dolması zafer değildir. Mevcutta 50 sonuçlanmamış
koşu 900 sn gözlem değeriyle yer alır. Medyanlar gözlenen sürelerin medyanıdır;
sonuçlanmamış maçların gerçek bitiş süresi bilinmez.

## Maçın başından 118 aynı senaryo

| Ölçüm | Mevcut kural | 3 saniye | 2,5 saniye |
| --- | ---: | ---: | ---: |
| 15 dakika içinde biten | 68 /118 | 118 /118 | 118 /118 |
| Medyan gözlem süresi | 794,1 sn (13:14) | 312,8 sn (5:13) | 412,35 sn (6:52) |
| Çekirdeğe ilk CAN hasarı: medyan gözlem | 749 sn | 298,75 sn | 405,5 sn |
| 10 dakikayı aşan | 73 | 11 | 21 |
| 5 dakika içinde biten | 27 | 56 | 37 |
| AFK ile biten | 0 | 0 | 0 |

İki adayın bütün bitişleri çekirdek imhasıdır. 2,5 saniye, 3 saniyeye göre
25 senaryoyu kısalttı, üçünde aynı kaldı, 90'ını uzattı. Mevcut kurala göre
94 kısaldı, üçü aynı, 21 uzadı. En uzun 2,5 saniye koşusu815,1 sn; 3 saniyede
852,1 sn idi. En kötü tek süre azalsa da medyan ve 10 dakika üstü sayısı arttı.

| Grup | Senaryo | Mevcut /3 sn /2,5 sn medyan gözlem |
| --- | ---: | ---: |
| Koruma stresi | 54 | 900 /525,4 /565,15 sn |
| Eski desteler, yeteneksiz | 48 | 415,9 /255,35 /344,35 sn |
| Tam yetenek uçları | 16 | 364,7 /163,3 /182,95 sn |

## Koruma/onarım dengesi

Her üç kolda da sonuçlanan **aynı dokuz onarım/koruma senaryosunda**, test
edilen koruma destesinin sonucu:

| Sonuç | Mevcut | 3 saniye | 2,5 saniye |
| --- | ---: | ---: | ---: |
| Zafer | 8 | 3 | 2 |
| Yenilgi | 1 | 6 | 7 |
| Sonuçlanmayan | 0 | 0 | 0 |

Bu, koruma dengesinin 2,5 saniyede geri geldiğini desteklemiyor. Tek tek
eşleşmeler aynı yönde gitmedi: Geri Tepme Topu seviye 1/saha b örneği 3 sn'de
kaybederken 2,5 sn'de kazandı; seviye 9/saha a Geri Tepme Topu ve Ray örnekleri
ise 3 sn'de kazanırken 2,5 sn'de kaybetti. İki tarafın da gelir/yerleşim/saldırı
zamanı değiştiğinden "daha çok Akım her koruma destesine yarar" denemez.

Mevcut kolda biten 68 ortak senaryoda kazanan değişimi 3 sn için 18,
2,5 sn için 20; iki aday arasında 13 senaryoda kazanan farklıdır. Bunlar
sabit AI sayımıdır. Sonuçlanmamış mevcut maçlar kayıp olarak sayılmaz.

## Önceden uzamış dokuz savaş

600 sn'de 2,5 saniyelik aday açılınca dokuzu da sonuçlandı: müdahaleden
57,1–141,1 sn sonra, medyan 84,6 sn. 3 sn'de medyan 87,6 sn idi. Bu dar geç
müdahale sonucu, maç başından elde edilen daha uzun medyanı geçersiz kılmaz.
İlk 600 sn değişmez; bütün kollarda önceki teşhis gibi 600 sonrası AFK
kapalıdır. [Geç müdahale ham kaydı](current-bonus-rate-2500-late-v1.json).

## Karar ve doğrulama

Bu test kümesinde 2,5 saniye 3 saniyeye karşı tercih sebebi oluşturmadı.
3 saniyelik aday da koruma dengesi nedeniyle yayın için kabul edilmiş
değildir. Mevcut V8 kuralı aktiftir. Daha önce önerilen yalnız uzamış
çekirdek ilerlemesinde etkinleşme hipotezi bu deneye eklenmedi.

[Maç başı ham kayıt](current-bonus-rate-2500-fresh-v1.json) kaynak ve
3 saniyelik referans hash'lerini saklar. Denetleyici tekrar kullanılan temel
satırların değişmediğini, yalnız 2500 ms sözleşmesini, gerçek ödeme/maliyet
defterini, eşleşme kapsamını ve en az 2500 ms ödeme aralığını doğrular.
Planlama kanıtlarının birbirine verdiği byte hash'leri Windows/Linux'ta
korunsun diye ilgili JSON'lar `.gitattributes` içinde LF olarak sabitlendi.

```text
python tools/probe_current_bonus_2500.py --phase late --write
python tools/probe_current_bonus_2500.py --phase fresh --write
python tools/check_current_bonus_2500.py
python -m unittest tools.tests.test_current_bonus_rate_candidate tools.tests.test_current_bonus_2500_report
```

Üretim kodu deney kancalarını içe aktarmaz. Yeni kanca veya interval ayarı
canlıya taşınmadı; insan PvP ve son Android paket kabulü açık kalır.

Son doğrulama: 59 araç/plan testi, yeni ve önceki kanıtların denetimi,
üç plan kontrolü ve `git diff --check` geçti. Önceki 66 motor testi,
oyun kaynak kodu değişmediği için bu tur tekrarlanmadı. Uzak CI veya
native paket kabulü yapılmadı; CARD-01 `in_progress`, kart `planned` kalır.
