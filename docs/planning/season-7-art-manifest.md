# Sezon 7 · Ödül görünümleri ve tahsisler

| Görünüm | İçerik | Kazanma koşulu |
| --- | --- | --- |
| Bakır Perçin / Copper Rivet | Mat lacivert profil zemini, dört bakır perçinli avatar çerçevesi | Ücretsiz Sezon Yolu, 40. kademe |
| Açık Geçit / Open Gate | Amber çizgiyle ayrılan iki zırh kanadından profil zemini ve avatar çerçevesi | Sezon lider panosu, 1. sıra |
| İkmal Mührü / Supply Seal | Kasa siluetli profil zemini ve bronz mühürlü avatar çerçevesi | 26 Temmuz–2 Ağustos 2027 bireysel turnuvası, 1. sıra |
| İkmal Birliği / Supply Union | Karşılıklı taşıma kancaları arması, çelik takım çerçevesi ve açık bakır isim rengi | 5 Temmuz–2 Ağustos 2027 Takımlar Arası Turnuva, 1. sıra |

Altı oyuncu görseli dosya özetiyle bağlandı. Çerçeveler avatar için açık merkez kullanır. Profil zeminlerinde yazı alanı koyu ve düşük dokuludur. İkmal Birliği arması 24 birimlik takım simgesi, çerçeve ve isim rengi mevcut takım görünümü bileşenleriyle çalışır. Tüm öğelerin Türkçe ve İngilizce adı, tekil tasarım kimliği ve kazanıldığı dönemin kaydı bulunur. [Kozmetik kataloğu](../../server/data/cosmetic_releases_v1.json)

Sezon Yolu’nun 20. kademesi sabit temel ödülün üzerine **100 Devre Kredisi** ekler. İlk üç haftalık turnuvada sırasıyla Lazer, Kalkan ve Darbe Topu parçaları verilir. Her haftada birinci **1.140 Kredi / 84 Akı / 36 parça**, ikinci **710 / 51 / 24**, üçüncü **410 / 27 / 18** alır. Son hafta sezonun ayrı kozmetiği kullanılır. İnceleme paketindeki yeni kaynak kayıtlarının toplamı **6.880 Devre Kredisi, 486 Akı ve 234 hedefli parça**. [Tam turnuva ödül tablosu](s7-s12-event-and-reward-design.md#sezon-ve-turnuva-ödüllerinin-tam-dağılımı)

Sezon Yolu, lider panosu, takım turnuvası ve dört ayrı hafta için yedi kayıt taslakta. [S7 açılış taslağı](s7-liveops-opening-draft-v1.json), yedi kaydı ve üç etkinlik haftasını inceleme paketine bağlar. Yalıtılmış inceleme paketi `python tools/prepare_liveops_calendar.py --draft docs/planning/s7-liveops-opening-draft-v1.json --stage-rewards qa_reports/s7-reward-review` ile yeniden hazırlanabilir.

Android Chromium öykünmesinde 320 ve 393 pikselde Türkçe ve İngilizce kilitli koleksiyon önizlemesi, üç oyuncu çiftinin kuşanılması ve herkese açık profil ziyareti doğrulandı. Ödül provasında 20. kademe ek kredisi ve İkmal Birliği takım seti tekrar isteğinde ikinci kez verilmedi. [Mobil önizleme senaryosu](../../e2e/liveops-cosmetics.spec.js) · [Sezon ödülü senaryosu](../../server/tests/test_liveops_calendar.py)
