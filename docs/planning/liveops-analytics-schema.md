# ANALYT-01 · Güvenli ürün ölçümü

19 Kasım 2026 · yerel dal kabulü. Üretim oyuncu verisi okunmadı; veri toplama
varsayılanı hâlâ kapalıdır. Bu teslim gerçek retention artışı iddiası değildir.

## Olaylar ve yetkili kaynak

| Olay | Kaynak | Kapalı alanlar |
| --- | --- | --- |
| cohort_started | Sunucu, kalıcı onaydan sonra | new_player / existing_player / late_opt_in |
| journey_transition | Sunucu, kabul edilmiş kuyruk / gerçek motor tiki / kesinleşmiş sonuç / farklı geçerli deste kaydı | adım, arena/training/returning, human/ai/none, normal/forfeit/none |
| journey_view | Görünür istemci ekranı ve kaydedilmiş strateji seçimi | strategy_shown / strategy_confirmed / postbattle_editor / daily_target; akış |
| offer_viewed | Doğrulanmış açık teklif ayrıntısı veya açılmış etkinlik ekranı | shop / season / weekly_event / team_event |
| choice_interaction | Açılmış gerçek seçim hakkı ve onaylama niyeti | opened / confirmed |
| cosmetic_previewed | Açılmış önizleme | player / team |
| cosmetic_equipped | Başarılı sunucu görünüm işlemi | player / team |
| reward_delivered | Başarılı oyun parası teklif/seçim tesliminin commit sonrası gözlemi | shop / choice; diğer kaynak enum'ları gelecekteki bağ için ayrıdır |
| measurement_health | Kişisel olmayan servis kapsam sinyali | heartbeat / capacity_loss / write_failure |

Mevcut altı olay korunur. `postbattle_editor` ve bazı teslim kaynakları şemada
ayrılmıştır; henüz görüntülenmemiş ekran veya bağlanmamış ödül kanalı için
olay üretilmez. Client onayı ekonomik teslim değildir. İstemci sunucuya ait
cohort/transition/equip/delivery/health olaylarını gönderemez. Alan ekleme,
serbest metin, kimlik, modül/deste içeriği, isim veya sohbet reddedilir.

Kohort yalnız sunucu kararından başlar; eldeki ilk session yeni oyuncu sayılmaz.
Kayıtlı eski onayla giriş existing_player, sonradan açılan onay late_opt_in'dir.
new_player yalnız gerçekten yeni hesap ve o anda geçerli yetişkin onayı varsa
alınabilir. Normal yeni hesapta onay kapalı olduğundan ilk deneyimden sonraki
ayar açma late_opt_in kalır; boş yeni oyuncu kohortu kurulum retention'ı gibi
sunulamaz. Onaysız geçmiş doldurulmaz ve silinmiş başlangıç diriltilmez.

## Güvenlik ve devamlılık

- Kalıcı yetişkin onayı sunucuda ve depolama kilidi içinde yeniden denetlenir;
  bot/operatör/analizden dışlanan hesaplar ürün ölçümüne girmez.
- Aynı oyuncunun cohort'u, ilk akış geçişleri ve teslim kimliği tekilleştirilir.
  Yeni request_id aynı seçim hakkını ikinci teslim olayı yapmaz. İlk kurulumda
  deste kaydetmek, savaş sonrası ilk deste değişimi sayılmaz.
- Snapshot/PG commit başarısızsa gözlem kuyruğu atılır. Commit sonrasındaki
  analitik arızası savaş/ödülü geri almaz. Özel128 öğelik kuyruk ve tek işçi
  disk/PG I/O'sunu combat tikinden ayırır; kayıp kapsam işaretidir.
- Silme, kuyruktaki eski olayları da geçersiz kılan bellekteki genel epoch'u
  artırır. Gizli oyuncu takip indeksi yoktur. Raw cohort dahil kendi olayları
  silinir; tekrar onay eski kohortu/new_player sınıfını geri getirmez.
- Saklama30 gün, tavan20.000 olay. Kapasite/sink kaybı işaretlenir; saatlik
  heartbeat kesintisi ölçülebilir pencereyi eksik bırakır. Kesintide fiziksel
  silmenin duvar saati garantisi veya sıfır veri kaybı iddiası yapılmaz.
- Sağlık satırının sabit sıfır subject'i bir oyuncu değildir; dışa aktarıma,
  oyuncu sayısına ve kendi olaylarına girmez. HMAC subject takma kimliktir,
  anonim veri olduğu ileri sürülmez. Doğum yılı saklanmaz.

## Rapor

UTC D1/D7/D28 hedef gün tamamen bittikten sonra, eldeki başlangıç ve kesintisiz
kapsam varsa hesaplanır. D28 için30 günlük saklama uzatılmaz. Eksik/olgunlaşmamış
gün sıfır dönüş değildir. İlk24 saatlik kuyruk→başlangıç→sonuç→deste değişimi→
değişmiş desteyle savaş ayrı akışlar/kohortlarda, sunucu geçiş sırasıyla sayılır.
Tekrar, eğitim olayı veya sırası bozuk olay sonraki basamağı doldurmaz.

Pay, payda ve tamamlayıcı grup en az5 değilse hepsi gizlenir. Huni adımları
arasındaki küçük kayıplar da bütün bölümde bastırılır. Beş kişi istatistiksel
kanıt değildir. Etkileşimler ve insan/AI + normal/hükmen bağlamları yalnız
gözlenen, elde kalan onaylı örneklemin toplu sayılarıdır; tüm oyuncu sayısı veya
başarı nedeni gibi yorumlanmaz. Oyuncu/subject bazlı rapor ve özel filtre yoktur.

`python tools/product_analytics_report.py --source json --path <yerel-dosya>`
yerel veri ister. Eksik dosya boş rapora çevrilmez. Üretimde bu yol reddedilir.
`--source postgres`, DATABASE_URL ile yalnız `product_analytics_document`
tablosunda read-only işlem açar; JSON eşleniği/operasyonel oyuncu tablosu okumaz.
Çıktıda raw olay/subject ve hata mesajında DSN bulunmaz.

## Kabul

- Ortak/sentetik backend/CLI gizlilik senaryoları37 PASS.
- Ayrı loopback PostgreSQL16 kümesinde rollback/commit/yeniden yükleme,
  paralel tek geçiş, onay/silme ve read-only rapor dahil18 PASS; bu koşu
  önceki ortak testlerin13'ünü yeniden kapsar,54 ayrı test değildir.
- Gerçek ilk tik ve ilk tikte bitiş sırası test edildi; sink arızası oyunu durdurmuyor.
- Gerçek API'li tarayıcı3 PASS: varsayılan kapalı, late_opt_in, gerçek önizleme,
  sahte teslim422, onay çekince tamamen silme. Chromium/Android/WebKit.
- İstemci806 PASS. Son ortak regresyon ve cihaz kapıları QA/RELEASE-02'dedir.

Kişisel veri politikasının/Console beyanının yayımlanması ayrı operatör kapısıdır.
Bu kaynak teslimi reklam SDK'sını, analitiği veya bir rollout'u açmaz.
