# LIVE-01 / OPS-02 · Yeni girişleri durdur, kazanılmış hakkı koru

19 Kasım 2026 · yerel dal uygulaması. Canlıda komut çalıştırılmadı ve DB
restore yapılmadı. S1 kapatılmadı; yeni runtime takviminde0 yayın vardır.

## Genel dönem kapısı

`liveops_calendar_v1.json` yalnız incelenmiş, dört tam haftalık ve UTC
gece yarısına bağlı dönemleri alır. Sezon/takım başlangıcı aynıdır; dört
haftalık turnuva, sezon yolu, sıralama ve takım kaynağı birlikte doğrulanır.
Her yayımlanmış kaynak ve sanat içeriği hash'e bağlıdır. Kaynak bütçesi,
ödül tanımları/ekonomi ve ödül formülü kaynaklarının hash'leri de sabittir.

Kaynak/hafta/sanat/bütçe eksikse, sürüm2.5 altındaysa, yeni modül hâlâ
planned ise veya onaylı ekonomi dönemi yoksa tarih tek başına sezon açmaz.
S1'in24 modüllük başlangıç istisnası yeni döneme kopyalanamaz. Draft S2
`prepare_liveops_calendar.py --write` ile docs altında hazırlanır; bu komut
server/data'ya, operatör tarihine veya gerçek sahipliğe yazmaz. S2 takım
başlangıcı da28 Aralık koşullu sezon başlangıcına hizalıdır.

Kaynak süreleri/bütçeleri başladıktan sonra yeniden fiyatlanmaz. Eski
eşleşmeler kendi motor durumunu, kazanılmış ödüller self-contained snapshot,
revision/hash ve makbuzunu kullanır. Durdurma için yayımlanmış katalog veya
profil silinmez; admission kontrolü kullanılır.

## Yeniden başlatmadan durdurma

Operatör, sunucunun kendi runtime dizininde şu aracı çalıştırır:

```text
python tools/liveops_admissions.py --runtime-dir <mutlak-runtime-dizini> --pause shop_offers --pause engineer_case --pause competitions --reason rollback_review
python tools/liveops_admissions.py --runtime-dir <mutlak-runtime-dizini>
python tools/liveops_admissions.py --runtime-dir <mutlak-runtime-dizini> --resume shop_offers
```

Araç yalnız operasyonel `liveops_admission_pauses.json` dosyasını, revision/
hash, kontrollü neden ve atomik replace ile günceller. Eşzamanlı ikinci yazıcı
kilit hatası alır; sessizce öncekinin kararını ezmez. Bilinmeyen kaynak veya
bozuk dosyayı incelemeden değiştirme reddedilir. Bozuk dosyada yeni girişler
kapalı kalır; eski kasa listeleme/claim ve eski satın alma makbuzu çalışır.
İstenirse aynı üç kaynak `GRIDSHARD_PAUSE_NEW_CONTENT` ile başlangıç
konfigürasyonunda da kapatılır; dosyadan resume ortam kilidini açamaz.

Yeni teklif edinimi ve Mühendis Kasası ilerlemesi durur. Kazanılmış seçim
hakkı iptal edilmez; kuşanılmış kozmetik/cüzdan/ilerleme sıfırlanmaz. Yeni
turnuva kaydı kapanır; daha önce kayıtlı oyuncu ve başlamış maçlar korunur.
Devam eden oyunu durdurmak veya S1 tarihini değiştirmek bu aracın işi değildir.

2.8.0 adayında `--pause current_storm` yeni Akım Fırtınası maçlarının
girişini durdurur. Sunucu başlamış maçın tarihli uygunluğunu ve oyuncunun
kazandığı seçim hakkını korur. [2.8.0 ödül provası](release-2.8.0-evidence.md)

## Geri dönüş kontrolü

`release_rollback_guard.py --write-contract` derlenmiş okuma yeteneklerini,
ödül/analitik tiplerini ve SQL bayt hash'lerini kaydeder. Kaynak sürümü hâlâ
2.4.0 olduğu için rapor bu numarayı dürüstçe yazar; hedeflenen paket2.5'tir.

```text
python tools/release_rollback_guard.py --target <hedef-build-runtime-contract.json>
```

Eksik modül/kozmetik/ödül decoder'ı, yeni analitik türü veya farklı/eksik
migration hash'i varsa çıkış2: yeni girişleri durdur ve hakları okuyabilen
düzeltme sürümüne ilerle. Bilinmeyen eski binary sözleşmesi uyumlu sayılmaz.
PASS yalnız hedef inceleme/smoke testine adaydır; otomatik dağıtım/restore
değildir. Veri silme, uygulanan SQL'i değiştirme ve canlı DB üzerine restore
yolu eklenmedi. Backend/DB yedeği özel kişisel veri olarak kaynak dışında kalır.

Yeni statik takvim Docker/package/ignore izin listelerine eklendi. Runtime
durdurma dosyası ve oyuncu hakları pakete alınmaz. Donmuş S1 kataloğu, SQL
baytları ve yayımlanmış sürüm dosyaları değiştirilmedi.

Odaklı takvim/durdurma/uyumluluk/paket sınırı testleri geçti. Gerçek hak
koruma, PG commit/rollback ve eski makbuz regresyonları son ortak kabul
kaydında birlikte raporlanacak; taslak dönem yayımlanmış sayılmaz.
