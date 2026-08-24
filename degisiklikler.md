# Gövde — Bu Turda Yapılanlar

Bu tur, `eksikler.md`'nin bıraktığı yerden devam eder. Önceki tur
dokümanla kod arasındaki **eksikleri** kapatmıştı; bu tur kodun
kendi içindeki **sağlamlık boşluklarını** kapatır ve slot'un
sözleşmesini dokümana uygun hale getirir.

Sıra, dokümanın kendi kuralına göre seçildi: Bölüm 2 "önce sağlam
gövde" der, bu yüzden 1-4 arası önce yapıldı. Bölüm 12.1'in
"ertelemenin pahalı olduğu yerde bugün karar verilir" istisnası ise
slot sözleşmesi (madde 5) için geçerli sayıldı — slot bir eklenti
değil, eklentinin geçeceği deliktir; şeklini sonra değiştirmek
Pipeline'ı, ModelClient'ı ve Dispatcher'ı aynı anda değiştirmek
demektir.

Hiçbir maddede yeni yetenek eklenmedi. Slot hâlâ boştur, Dispatcher
hâlâ yoktur, özet hâlâ ham döküptür (Bölüm 8.5).

---

## 1. Hafıza klasörü artık CWD'ye bağlı değil

**Sorun:** `PersistentMemory(Path("hafiza"))` göreli bir yoldu ve
çalışma dizinine göre çözülüyordu. `config.py` kendini `__file__`'a
göre buluyordu ama hafıza bulmuyordu. Başka bir dizinden
`python3 govde/main.py` diyen biri sessizce ikinci ve boş bir hafıza
yaratıyordu — hata yok, uyarı yok, sadece "geçmişim niye kayboldu".

**Düzeltme:** `Config`, göreli `memory.dir` değerini gövdenin kök
klasörüne göre çözüyor. Mutlak yol ve `GOVDE_MEMORY_DIR` override'ı
aynen çalışıyor.

## 2. Proje adı doğrulanıyor

**Sorun:** Proje adı doğrudan klasör adına dönüşüyordu.
`/proje ../../tmp/kacti` yazınca hafıza klasörünün dışına gerçekten
yazıldığı doğrulandı.

**Düzeltme:** `is_valid_project_name()` — harf, rakam, alt çizgi,
tire, en fazla 64 karakter. `save_session` geçersiz adda
`MemoryError_` fırlatıyor (savunma katmanı), arayüz ise kullanıcıya
anlaşılır bir mesaj veriyor.

## 3. Cevap beklenirken Ctrl+C artık oturumu uçurmuyor

**Sorun:** `guarded` ve `run()` `Exception` yakalıyordu;
`KeyboardInterrupt` bir `BaseException` olduğu için ikisinden de
geçip gidiyordu. Model cevap üretirken — yani beklemenin en uzun
olduğu an — Ctrl+C basmak traceback ile çıkıyor, `_shutdown()` hiç
çalışmıyor, konuşma kaybediliyordu. README'nin "Ctrl+C ile
çıkıldığında kaydedilir" cümlesi yalnızca `input()` beklerken
doğruydu.

**Düzeltme:**
- `run()` artık `try/finally` — kapanış yolu ne olursa olsun
  (`/exit`, Ctrl+C, beklenmedik hata) `_shutdown()` çalışır.
- Cevap beklenirken Ctrl+C artık `Cancelled` sinyaline dönüşüyor:
  **yalnızca o istek** iptal edilir, program kapanmaz.
- Cevapsız kalan kullanıcı mesajı geçmişten düşürülür
  (`SessionMemory.drop_last_user`), böylece konuşma geçmişinde
  karşılığı olmayan sarkan bir mesaj kalmaz. Aynı temizlik model
  hatasında da yapılır.

## 4. `isimsiz_proje` çöp kutusu kaldırıldı

**Sorun:** Proje seçilmeden yapılan her oturum aynı klasöre, aynı
"Otomatik oluşturulan proje kaydı." açıklamasıyla yazılıyordu.
Birbiriyle alakasız oturumlar tek `guncel_durum.md`'de birikiyor ve
hepsi bir sonraki açılışta modele bağlam olarak gidiyordu. Bu, Bölüm
8'in "hafıza tek bir yığın haline gelmemeli" ilkesinin doğrudan
ihlaliydi — hem de varsayılan davranıştı.

**Düzeltme:** Aktif proje yoksa kapanışta **soruluyor** (Bölüm 8.5'in
izin verdiği en basit çözüm; akıllı eşleştirme yok). `/atla` ile
kaydetmeden çıkılabiliyor. Soru sorulamıyorsa (boru hattı, EOF)
tarihli, çakışmayan bir klasöre yazılıyor. index.md açıklaması artık
sabit metin değil, oturumun ilk kullanıcı mesajı.

## 5. Slot sözleşmesi dokümana uyduruldu

**Sorun:** Slot `ModelClient.send()`'in içindeydi ve imzası
`List[dict] -> List[dict]`'ti. Bu üç şeyi imkânsız kılıyordu:
- Bir Node'un işi bitirip **sonucu döndürmesi** (Bölüm 5: "girdi
  alır, iş yapar, çıktı üretir"). Eski imza her şeyi modele giden bir
  mesaja çevirmek zorundaydı.
- Modelin **cevabını görmek** (Bölüm 13.3'teki yeniden planlama
  durumunun görülebileceği tek nokta).
- Bölüm 4'ün diyagramına uymak: `Gövde ──► [slot] ──► Model`. Slot
  modelin içinde durursa Dispatcher modelin altına düşer; oysa
  Dispatcher modeli çağıran taraftır.

**Düzeltme:**
- `core/slot.py`: `SlotContext` + `SlotHandler` (`before_model`,
  `after_model`). `before_model` `None` dönerse akış modele devam
  eder; metin dönerse model hiç çağrılmaz.
- `core/pipeline.py`: gövdenin akışı (Bölüm 1) artık arayüzden ayrı
  bir yerde ve slot orada duruyor. `io_interface.py` yalnızca
  terminal.
- Organ / Node ayrımı kodda görünür: Organ `ctx.extra_context`'e
  yazıp `None` döner, Node sonucunu döner. `tests/` içinde ikisi de
  birer örnekle gösterilmiştir.
- Slot **hâlâ boştur**, hiçbir yerden doldurulmuyor.

## 6. Küçük düzeltmeler

- **Ayrı timeout'lar:** sağlık kontrolü 5 sn, üretim 120 sn. Tek bir
  30 sn'lik değer sağlık kontrolü için çok uzun, yerel bir modelin
  uzun cevabı için çok kısaydı.
- **Akış modu (stream):** cevap parça parça yazılıyor; kullanıcı boş
  ekrana bakmıyor. `ModelClient.send()` yine tam metni döndürür — tek
  kapı sözleşmesi değişmedi. `config.yaml`'dan kapatılabilir.
- **"Geçen sefer nerede kalmıştık":** artık index.md'nin ilk satırı
  değil, `guncel_durum.md`'si en son yazılmış proje.
- **Hata sınıfları gerçekten kullanılıyor:** `guarded` hangi sınıfa
  sarmalayacağını parametre alıyor; `ConfigError` ve `MemoryError_`
  artık ölü kod değil.
- **`config.yaml` doğrulanıyor:** bozuk YAML ya da sayı olmayan
  timeout artık `ConfigError` veriyor.
- **index.md tekrarı önlendi:** aynı proje ikinci kez kaydedilirken
  index'e tekrar satır eklenmiyor.

---

## Testler

`tests/test_govde.py` — 31 test, model hiç çağrılmadan (sahte
istemci) ama **gerçek dosya sistemiyle** (geçici klasör) çalışır:

```bash
python3 -m unittest discover -s tests -v
```

Kapsadıkları: hafıza yolunun CWD'den bağımsızlığı, path traversal
reddi, Ctrl+C'de kayıp olmaması, sarkan mesaj temizliği, kapanışta
proje sorma/atlama/tarihli yedek, arşiv rotasyonu, en son projenin
mtime ile bulunması, slot'un dört davranışı ve iki oturumluk uçtan
uca süreklilik (önceki özetin gerçekten **modele giden payload'da**
olması).

## Hâlâ Doğrulanmamış Olan

Bu ortamda gerçek Ollama yok; testler sahte bir HTTP sunucusuyla
(`/api/tags` + akışlı `/api/chat`) uçtan uca çalıştırıldı ve iki
oturumluk süreklilik doğrulandı. Yine de gerçek `llama3` üzerinde bir
kez denenmesi gerekir — özellikle birden fazla `system` mesajının
(sistem prompt + donanım profili + önceki oturum özeti) sohbet
şablonu tarafından nasıl işlendiği.

---

# İkinci Tur — Toparlama (çalışır hazır sistem)

Bu tur yeni yetenek eklemedi. İki amacı vardı: (a) gerçek Ollama ile
denemeden önceki tek bilinmeyeni ortadan kaldırmak, (b) bağlam
büyümesini şimdiden kapatmak. Slot hâlâ boş, Dispatcher hâlâ yok.

## 7. Tek `system` mesajı

**Sorun:** Sistem prompt'u, donanım profili ve önceki oturum özeti üç
ayrı `system` mesajı olarak gönderiliyordu. Bazı sohbet şablonları
birden fazla system mesajını sessizce yutar ya da tuhaf işler; bu,
gerçek llama3 üzerinde denenmemiş tek riskti.

**Düzeltme:** Üçü tek bir `system` mesajında birleştiriliyor
(`SessionMemory.system_message()`). Hiçbir bilgi kaybolmuyor, her
şablonda güvenli. Yarın ayrıca test edilmesi gereken bir konu kalmadı.

## 8. Bağlam penceresi (en kritik olan)

**Sorun:** Her mesajda tüm konuşma geçmişi modele gidiyordu, üstüne
önceki oturumun ham dökümü ekleniyordu. Uzun bir oturumdan sonra
llama3'ün ~8k penceresi taşacak, model ya sessizce unutacak ya da
Ollama hata verecekti.

**Düzeltme — ayrım şu:** modelin GÖRDÜĞÜ pencere sınırlı, KAYIT tam.

- `as_list()` kırpılmış listeyi döndürür — modele giden budur
  (`max_turns`, `max_chars`).
- `full_history()` hiç kırpmaz — kapanışta yazılan özet bunu kullanır.
  Yani pencereden düşen mesajlar bile diske eksiksiz yazılır.
- Pencere asla bir asistan cevabıyla başlamaz (sorusu görünmeyen bir
  cevap modeli yanıltır).
- Önceki oturum özeti bağlama eklenirken `max_summary_chars` ile
  sınırlanır; aşılırsa **sonu** (en yeni kısmı) alınır. Dosyanın
  kendisi kırpılmaz.
- `/durum` komutu pencerenin dolup dolmadığını gösterir.

Bu, Bölüm 8.5'in "sonra gelir" dediği akıllandırma değildir — modele
özetletme hâlâ yok. Yalnızca sabit bir pencere sınırı; Bölüm 2'nin
"sağlam gövde" kapsamında.

## 9. Terminal kullanılabilirliği

- `/yardim`, `/projeler`, `/durum` komutları eklendi.
- Bilinmeyen `/komut` artık modele gönderilmiyor, uyarı veriyor.
- Model üst üste iki kez hata verirse "Ollama hâlâ çalışıyor mu?"
  yönlendirmesi ve "konuşma kaybolmadı, /exit ile kaydedilir" notu
  basılıyor.
- Açılış artık `/proje <isim>` komutunu doğrudan öneriyor.
- Gövde ayağa kalkamazsa 3 maddelik kontrol listesi yazdırıyor.

## 10. Log dosyası döndürülüyor

`govde.log` sınırsız büyüyordu. `RotatingFileHandler` (varsayılan 1 MB
x 3 yedek, `config.yaml`'dan ayarlanır). Loglama hâlâ ilk adımdır
(Bölüm 7); boyut ayarları konfigürasyon okunduktan sonra var olan
handler üzerinde güncellenir, sıra bozulmaz.

## 11. `donanim_profili.md` şablonu dolduruLabilir hale getirildi

Doldurulacak alanlar (makine, işletim sistemi, kurulu modeller, çalışma
dizini, notlar) yorum satırı olarak hazır — başındaki `#` silinince
dosya "dolu" sayılır ve modele gitmeye başlar.

## 12. Konfigürasyon doğrulaması

`timeout`, `health_timeout`, `max_turns`, `max_chars` sıfır ya da
negatifse `ConfigError` veriyor.

---

# Yarın Akşam İçin Kontrol Listesi

```bash
cd govde
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) Ollama'sız doğrulama (30 saniye) — model hiç çağrılmaz
python3 -m unittest discover -s tests -v      # 27 test geçmeli

# 2) Ollama'yı hazırla
ollama serve
ollama pull llama3

# 3) Gövdeyi çalıştır
python3 main.py
```

İlk oturumda denenecekler:

1. `/yardim` — komut listesi geliyor mu.
2. `/proje deneme` sonra birkaç mesaj — cevaplar akarak yazılıyor mu.
3. Uzun bir cevabın ortasında **Ctrl+C** — program kapanmamalı,
   "(iptal edildi)" yazıp devam etmeli.
4. `/durum` — pencere sayıları makul mü.
5. `/exit`, sonra tekrar `python3 main.py` — "geçen sefer burada
   kalmıştık" doğru projeyi gösteriyor mu; `/proje deneme` deyince
   model gerçekten önceki konuşmayı hatırlıyor mu (asıl sınav bu).
6. `hafiza/donanim_profili.md`'yi doldur, yeniden aç, modele
   "makinem ne?" diye sor.

Bir şey ters giderse `govde.log` ilk bakılacak yer.

---

# Üçüncü Tur — Kapanış Taraması

Bu tur, "bir daha dönmek istemiyorum" gözüyle yapılan son okumadır.
Beş gerçek boşluk bulundu ve kapatıldı. Yeni yetenek yok.

## 13. İptal edilen cevabın yarısı kayboluyordu

**Sorun:** Akış sürerken Ctrl+C basıldığında ekranda yarım bir cevap
kalıyor ama geçmişe hiçbir şey yazılmıyordu. Kullanıcının gördüğü ile
modelin gördüğü ayrışıyordu: siz "şu ana kadar şunu yazmıştı" diye
devam ediyordunuz, model o yarım cevabı hiç bilmiyordu.

**Düzeltme:** İptal anına kadar ekrana yazılan kısım varsa geçmişe
"_(cevap iptal edildi, yarım kaldı)_" notuyla asistan mesajı olarak
yazılıyor. Hiç yazı çıkmadıysa eski davranış sürüyor (sarkan kullanıcı
mesajı düşürülür). Ekran ile geçmiş artık her durumda aynı.

## 14. Yazma sırasında ölüm `guncel_durum.md`'yi yarım bırakabilirdi

**Sorun:** Özet doğrudan dosyanın üstüne yazılıyordu. Yazma sırasında
elektrik kesilmesi ya da `kill -9`, dosyayı yarım bırakabilirdi — hem
yeni hem eski özet kaybolurdu.

**Düzeltme:** Atomik yazma. Önce `.tmp` dosyasına yazılıp `fsync`
ediliyor, sonra `os.replace` ile yerine konuyor. Artık ya eski hali ya
yeni hali durur, arada bir hal olmaz. Arşiv yazımı için de aynısı.

## 15. Boş cevap "boş cevap" olarak gösteriliyordu

**Sorun:** Akış dışı modda model boş içerik döndürürse ekrana yalnızca
"Gövde: " yazılıyor, hata sayılmıyordu. Akış modunda zaten hata
sayılıyordu — iki mod tutarsızdı.

**Düzeltme:** İki modda da boş cevap `ModelError`.

## 16. Log dosyası açılamazsa gövde hiç kalkmıyordu

**Sorun:** Salt okunur bir dizinden ya da izinsiz bir kullanıcıyla
çalıştırıldığında `RotatingFileHandler` hata veriyor ve gövde daha
birinci adımda düşüyordu.

**Düzeltme:** Log dosyası bir konfor, ön koşul değil. Açılamazsa uyarı
basılıp yalnızca konsola loglanıyor, gövde ayağa kalkıyor.

## 17. Küçükler

- Windows'ta Türkçe karakter konsolu düşürmesin diye stdout/stderr
  UTF-8'e ayarlanıyor (`errors="replace"`).
- `run()` içinde donanım profili yükleme ve karşılama da `try/finally`
  kapsamına alındı — kapanış yolu artık gerçekten tek.
- Kullanılmayan `project_exists` silindi (ölü kod).

---

# Gövde Kapandı — Kapsam Beyanı

Bölüm 9'un tek hedefi şuydu: *mesaj al → yerel modele gönder → cevabı
döndür, bunu kararlı şekilde yap.* Bu hedef karşılandı. Aşağıdakiler
artık **kapalı** sayılır:

| Konu | Durum |
|---|---|
| Bölüm 1 — temel akış | `core/pipeline.py`, çalışıyor |
| Bölüm 3 — tek model kapısı | `core/model_client.py`, akış modu dahil |
| Bölüm 4 — slot | sözleşmesi tanımlı, bilinçli olarak boş |
| Bölüm 5 — organ/node ayrımı | slot sözleşmesinde karşılığı var, testlerde örneklendi |
| Bölüm 7 — başlatma sırası | `bootstrap.py`, 1-8 birebir |
| Bölüm 8 — kalıcı hafıza | proje klasörleri, index.md, arşiv, açılış/kapanış akışı |
| Kararlılık | Ctrl+C, atomik yazma, bağlam penceresi, log rotasyonu, hata yolları |
| Doğrulama | 31 test, model çağrılmadan, gerçek dosya sistemiyle |

**Kalıcı olarak kapsam dışı** (Bölüm 6 ve 8.5 gereği; bunlar eksik
değil, karar):

- Kod yazma, görsel üretme/okuma, ekran görme, ses duyma
- Birden fazla persona yönetimi
- Otomatik proje eşleştirme (NLP), arşiv arama/özetleme/temizleme
- Oturum özetinin modele özetletilmesi (hâlâ ham döküm)
- Orkestratör, Dispatcher, Node ağırlık sistemi

**Bilinen ve kabul edilmiş sınırlar** (hata değil, bu tasarımın sonucu):

- Aynı hafıza klasörüne iki gövde aynı anda yazarsa son yazan kazanır.
  Tek kullanıcı için tasarlandı; kilitleme yok.
- `arsiv/` sınırsız birikir, temizlenmez (Bölüm 8.5).
- `guncel_durum.md` ham döküm olduğu için uzun oturumlarda büyür.
  Modele giden kısım `max_summary_chars` ile sınırlı, yani bu büyüme
  bağlamı taşırmaz — yalnızca dosya büyür.

**Gövdeye tekrar dokunulacak tek meşru sebep:** Dispatcher inşasına
başlamak. O zaman gereken üç şey bugünden bellidir ve hiçbiri bir
düzeltme değil, ekleme olacaktır:

1. `config.yaml`'ın tek model yerine iki model (hafif/ağır) taşıması.
2. `ModelClient`'a Karar Modu kapısı (`decide()`): geçmişten bağımsız,
   `format: json`, kullanıcıya gösterilmeyen (Bölüm 11.1).
3. Node kaydının nerede yaşayacağı — dokümanın hiç konuşmadığı, karar
   bekleyen tek nokta (`tetik_ifadesi` alanı 12.2'de tanımlı ama kaydın
   kendisi tarif edilmemiş).

Dispatcher'ın slot'a takılan bir `SlotHandler` mı yoksa Pipeline'ın
yerini alan bir katman mı olacağı da hâlâ açık. Mevcut slot sözleşmesi
birincisine zaten izin veriyor.
