# Haftanın Kuralı

Haftanın Kuralı, tek Devre Deneyi vitrininin bir varyantıdır. Her varyant bir kural farkını başlatmadan önce gösterir. Haftalık sıra, özel kuyruk veya ek ödül hakkı açacaksa önce ayrı kaynak stoğu ve bütçe ayrılır. İlk S3 pilotu yedi günlük sabit katalogla yürür.

| Varyant | Tek fark | Oyuncunun çözmesi gereken sorun | Sunucudaki kabul |
| --- | --- | --- | --- |
| Akım Penceresi | Açılışta 1 Akım | Pasif yenilenmeyi bekleyip 3 Akımla Lazer yerleştir. | Savaş motoru açılışa yetersiz Akım yanıtı verir. Altıncı saniyeden itibaren Lazer yerleşir ve rakibe hasar verir. |
| Kısa Plazma İzi | Dost Lazer işaretli başlar | Arındırıcı ile ilk tikten önce Lazerin üzerindeki Plazma İzini sil. | Süre dolmadan doğru hedefte `module_debuff_removed` görülür. |
| Darbe Arası | Dost Zırha ikinci saniyede tek darbe gelir | Onarımı zamanla ve beşinci saniyeye kadar en az 6 CAN geri kazandır. | Belirlenmiş Zırh üzerinde motorun doğruladığı `module_repaired` toplamı hedefi geçer. |
| Çift İletken | Aynı tahtada iki dayanıklı hedef bulunur | Ark Topu ile aynı atışta iki hedefe ulaş. | Aynı motor adımındaki iki farklı rakip örneğine Ark Topu CAN hasarı yazar. |

Bu dört senaryoda farklı tahta, başlangıç durumu veya çözüm koşulu vardır. Varyant farklı bir güne ayrılırsa problem kimliği, sabit tohum, deste ve kural revizyonu önceden kayda geçer. Yeni haklar günlük pilot bütçesine dahil edilir. Normal Arena eşleştirmesi, Akım ekonomisi ve deste kuralları kendi motor ayarlarıyla çalışır. [Senaryo tanımları](../../server/app/challenge_rules.py) · [Motor ve gün sınırı testleri](../../server/tests/test_daily_challenge.py)
