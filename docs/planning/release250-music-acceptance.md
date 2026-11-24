# AUDIO-03 · İki özgün beste

25 Kasım 2026. AUDIO-03 `branch_ready`. İki beste, Android hoparlör ve
kulaklık dinlemesi ve test APK'sında arka plan ve geri dönüş kontrolü
tamamlandı. İmzalı 2.5.0 (16) ve 2.5.1 (17) AAB'lerde menü bestesi ve
yedi savaş katmanının 16 OGG/AAC dosyası kaynak özetleriyle eşleşti.
macOS WebKit yayın kabulü kapsamdan çıkarıldı.

- **Devrenin Ufku**:97,5 BPM,52 ölçü/128 sn. Fmaj9/Cadd9-E/Am7/Gsus2,
  çağrı-cevap, sakin köprü ve gelişmiş B bölümü. Mevcut32 sn menü/hazırlık
  faz ızgarası korunur. Dört özgün menü parçası mevcut tekrar engelli listede.
- **Akımın Nabzı**:128 BPM,16 ölçü/30 sn. E minor/C/G/D ve yeni sinkoplu motif;
  yedi senkron stem, düşük/orta/baskı/kritik geçişler ve dört offline mix.
  Önceki bestelerin nota dizisi veya WAV'ı yeniden adlandırılmadı.
- Ortak enstrümanlar `menu_playlist_synth.py`, özgün nota/düzenleme kaynağı
  `compose_release250_music.py`. Harici sample, ücretli servis veya lisanslı
  şarkı kullanılmadı. Kaynak WAV/hash/stem listesi `release250-music-source.json`.
  Menü stem'leri script ile yeniden üretilir; kişisel QA stem klasörü pakete girmez.
- Menü%5/savaş%50 varsayılanı, kullanıcının kayıtlı seviyesi, master/SFX kazancı,
  kompresör, limiter ve3 rutin ses bütçesi aynı kalır. Önceki müzik kaynakları
  depoda korunur; yeni savaş ailesi runtime'da onların yerine kullanılır.
-12 kaynak ve24 codec türevi hash/decode/clip/DC/dikiş/BS.1770 kontrolünden
  geçti. Raporda menü−24,4 LUFS; eski iki menü referansı−20,5/−20,3 LUFS.
  Yeni eserin daha geniş dinamiği bilinçli aday farkıdır; incelenmiş Android
  APK'sında menü%5/savaş%50 duyulabilirliği hoparlör ve kulaklıkta kabul edildi.
  Kalite artışı yüksek ses iddiası değildir. True peak güvenlik sınırı gevşemedi.
- Gerçek mikser/SFX/codec ve kompakt ses ayarları tarayıcıda5 PASS/1 SKIP.
  Yerel Windows WebKit AudioContext sunmadığı için tanı testi atlandı.
- İstemci814 PASS. Yeni müzik aktifken yoğun Recoil sahnesi/kare bütçesi
  CARD-01 ve QA kanıtıyla ayrıca denetlenir. Paket sayısı ve decoded stem
  sayısı değişmez; kaynak arşivinin tamamı runtime pakete alınmaz.

Yeni tür/kozmetik birlikteliği [koleksiyon-müzik planında](collection-music-sets.md).
2.5 için iki eser, sonraki paketlerde rock/hip-hop/pop/elektro eskizleri;
genişleme yeni hak modeli ve müzik tercihi kabulünden sonra yapılır.

## Paketli Android ve sonraki yazılım

`release250-native-review-20261119.json` incelenmiş APK hash'i, kaynakları,
59,4FPS/p9516,5ms/donma0 ve kullanıcı ses cevaplarını saklar. Menü5/savaş50/
efekt100; gerçek Recoil playback başarılı. Ses dosyaları ve kazançlar aynı.
Native App `appStateChange` ve `getState` bağlantısı 9 odaklı ve 814 toplam
istemci testinden geçti. Kullanıcı telefonu yeniden bağladıktan sonra güncel
test APK'sıyla iki fiziksel akış doğrulandı. Menü müziği arka planda durdu ve
geri dönüşte aynı parçadan devam etti. Uygulama yeniden açıldığında test
profili ve menü %5, savaş %50, efekt %100 seviyeleri korundu. Savaşta yedi
müzik katmanı arka planda durdu ve geri dönüşte yeniden çaldı. Lazer atış
efekti geri dönüşten sonra oynatıldı.

Son fiziksel kontrolün APK kimliği ve ölçümleri
[`release250-native-lifecycle-20261120.json`](release250-native-lifecycle-20261120.json)
dosyasında. S2'nin son Android dağıtımı QA-01 ve RELEASE-02'de izleniyor.
