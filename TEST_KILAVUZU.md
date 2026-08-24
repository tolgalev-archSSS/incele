# Test Kılavuzu

Bu belge, bu konuşmada yazılan/düzeltilen her şeyin **gerçek makinende**
sınanması için var. Kutuda (bu sohbetin çalıştığı yer) internet, ses,
GPU, tarayıcı ve dış sohbet erişimi yok — kod okunup test edildi ama
hiçbiri gerçek koşulda görülmedi. Sıra sende.

Öncelik sırasına göre yazıldı: en kolay/risksiz en üstte. İstersen
hepsini sırayla yap, istersen atla — her madde bağımsız.

---

## 0. Kurulum ve Sağlık Kontrolü

```bash
cd govde
source .venv/bin/activate
python3 -m unittest discover -s tests    # 486 geçmeli, ~63 sn
ollama serve
python3 main.py
```

Açılışta model erişim kontrolü (`health_check.py`) otomatik çalışır —
`hafif`/`agir` modelleri kurulu değilse UYARI basar ama gövde yine de
açılır. `config.yaml`'daki varsayılan isimler `qwen2.5-coder:14b` /
`qwen3-coder:30b` — kendi kurulu modellerinle eşleşmiyorsa `/model olc`
çalıştır, ölçüp önerir.

**Beklenen:** 486 test yeşil, gövde açık komut istemine düşer.

**Olası sonuçlar:**
- **Test kırmızı çıkarsa** — sürüm farkı olabilir (Python, kütüphane). Hangi test patladığını bana getir, kod eksikliği değil ortam farkı ihtimali yüksek.
- **"UYARI: hafif/agir model kurulu değil"** — `health_check.py`'nin doğru çalıştığının kanıtı, hata değil. `/model olc` çalıştır.
- **Ollama'ya erişilemiyor hatası** — `ollama serve` ayrı bir terminalde açık kalmalı, kapatma.

---

## 1. Risksiz — Model Gerektirmeyen Test (`metin_analiz`)

En düşük riskli test: model çağırmıyor, yalnızca boruların çalışıp
çalışmadığına bakıyor.

```
/arayuz
```

Tarayıcıda **Araçlar** menüsünden **Metin Analiz**'i bul, bir metin
gir ("bir iki üç\ndört beş" gibi), çalıştır.

**Beklenen:** `Kelime sayısı: 5 / Satır sayısı: 2`

**Olası sonuçlar:**
- **Menüde hiç görünmüyor** — `pluginler/` doğru taranmamış olabilir; `/plugin` komutuyla terminalden listelenip listelenmediğine bak, oradaysa arayüz/menü sorunu, yoksa kayıt sorunu.
- **Sayılar yanlış** — `kelime_say`/`satir_say` Node'larının kendisinde bir sorun demektir, plugin köprüsünde değil; Node'ları tek başına dene.
- **"eksik Node" hatası** — `kelime_say`/`satir_say` `nodes/` altında yok/silinmiş.
- **Sohbetten tetiklenmiyor ama menüden çalışıyorsa** — mekanizma sağlam, yalnızca Karar Modu'nun bu isteği `metin_analiz`'e bağlamadığı anlamına gelir (model kalitesi/istem meselesi, kod meselesi değil).

Sohbetten de dene: *"bu metnin hem kelime hem satır sayısını ver: ..."*
— Dispatcher'ın `metin_analiz`'i doğru seçip seçmediğini gösterir
(bunu ben sahte modelle doğruladım, gerçek modelle ilk kez sen
göreceksin).

---

## 2. Kendi Arayüzü Olan Plugin — Popup (`not_defteri`)

Bu, en son bulunan ve düzeltilen şey — veri akışını sunucu seviyesinde
doğruladım ama gerçek bir tıklamayı hiç görmedim.

Tarayıcıda **Araçlar** menüsünden **Not Defteri**'ni bul.

**Beklenen:**
1. Normal parametre formu yerine tek bir **"Aç"** düğmesi görünmeli.
2. Tıklayınca ayrı bir pencere/sekme açılmalı (karanlık temalı, "Not
   Defteri" başlıklı, bir metin kutusu + iki düğme).
3. Metin kutusuna bir şey yaz, **"Kaydet ve Çalıştır"**a bas.
4. Altta yeşil renkli `Kaydedildi. Kelime sayısı: N` görünmeli.
5. **"Kapat"** pencereyi kapatmalı.

**Bir şey ters giderse:** tarayıcının geliştirici konsolunu aç
(F12 → Console), kırmızı bir hata varsa bana kopyala.

**Olası sonuçlar:**
- **"Aç" yerine hâlâ normal form görünüyor** — `ozel_arayuz` alanı
  tarayıcıya ulaşmıyor demektir; sayfayı sert yenile (Ctrl+Shift+R,
  önbellek eski `sayfa.html`'i tutmuş olabilir).
- **Pencere hiç açılmıyor** — tarayıcının popup engelleyicisi
  olabilir; adres çubuğunda bir engelleme simgesi ara, izin ver.
- **Pencere açılıyor ama bomboş/beyaz** — `/api/plugin/arayuz`
  isteği başarısız olmuş olabilir; F12 → Network sekmesinde o isteğin
  durum kodunu kontrol et.
- **Pencere açılıyor ama "Kaydet ve Çalıştır" hiçbir şey yapmıyor** —
  jeton doğru okunmuyor olabilir; konsolda `fetch` hatası ara.
- **Kırmızı bir hata metni görünüyor (popup içinde, çökme değil)** —
  bu aslında doğru davranış, hatanın kendisini oku (örn. eksik Node).

---

## 3. Gerçek Ağ İsteği (`internet_arastir`)

Sohbette dene: *"internete bağlan, <bir konu> hakkında araştır"* ya
da doğrudan *"<X> hakkında bilgi bul"* gibi bir cümle.

**Beklenen:** Dispatcher `internet_arastir`'i seçmeli, gerçek bir
DuckDuckGo isteği atmalı, sonucu özetleyip kaynaklarıyla dönmeli.

**Bilinen sınır:** kutuda DuckDuckGo engelliydi, ben yalnızca sahte
veriyle test edebildim — gerçek ağ isteğini ilk kez sen göreceksin.

**Olası sonuçlar:**
- **Model hiç aramaya gitmeden kendi bilgisinden cevap veriyor** —
  Dispatcher bu isteği `internet_arastir`'e bağlamamış demektir; aynı
  isteği daha açık bir fiille tekrar dene ("... hakkında **araştır**").
- **"sonuç bulunamadı" dönüyor ama konu gerçekten var** — DuckDuckGo
  isteği gidiyor ama sonuç ayrıştırma bir yerde takılıyor olabilir;
  hangi konuyu aradığını bana getir.
- **Zaman aşımı/bağlantı hatası** — ağ/güvenlik duvarı DuckDuckGo'yu
  engelliyor olabilir, kodun kendisiyle ilgisiz.
- **Doğru arama yapıp yanlış/eski bilgi özetliyor** — bu arama
  mekanizmasının değil, özetleyen modelin kalite sorunu.

---

## 4. OCR (`resim_metne`)

Mekanizmayı (dosyadan okuma, alt süreç, model köprüsü) sahte bir
model'le doğruladım — gerçek bir görme modeliyle kaliteyi hiç
görmedim.

```bash
ollama pull llava       # ya da başka bir görme modeli
```

Sonra `/model agir llava` (ya da `hafif`, tercihine göre) ile ata,
tarayıcıdan bir resim dosyasının yolunu vererek `resim_metne`'yi
çalıştır (Araçlar menüsünden, ya da sohbette "şu resimdeki yazıyı oku:
<dosya yolu>").

**Beklenen:** Resimdeki yazı metne çevrilmeli. Yanlış/bozuk çıkarsa bu
model kalitesiyle ilgili olabilir, mekanizma hatası olmayabilir —
ikisini ayırt etmek için önce küçük/net yazılı bir resimle dene.

**Olası sonuçlar:**
- **"Bu motor görsel desteklemiyor" hatası** — atadığın model görme
  yeteneğine sahip değil (`llava` gibi bir model gerekiyor), kod
  sorunu değil.
- **"Desteklenmeyen uzantı" hatası** — dosya `.png`/`.jpg`/`.jpeg`
  dışında bir uzantıysa Node bilerek reddediyor; dönüştürüp tekrar
  dene.
- **Zaman aşımı** — büyük bir resim + yavaş bir model 30 sn'yi
  aşabilir; daha küçük bir resimle dene, sorun sürerse bana getir.
- **Metin geliyor ama alakasız/hatalı** — mekanizma çalışıyor demektir,
  bu tamamen modelin OCR kalitesiyle ilgili.

---

## 5. Mikrofon Organı

```
/organ mikrofon ac
```

Gövdeyi yeniden başlat. Bağımlılıklar kurulu değilse (`sounddevice`,
`faster-whisper`) `/organ` komutu ne eksik olduğunu söyler:

```bash
pip install sounddevice faster-whisper numpy --break-system-packages
```

**Beklenen:** Konuşmaya başlayınca gövde dinlemeli, ~1 sn sessizlikten
sonra konuşmayı bitirmiş saymalı, metne çevirip sohbete bir mesaj
gibi düşürmeli. 0.6 sn altı sesler (öksürük vb.) yok sayılmalı, tek
seferde 30 sn'yi geçen dinleme kesilmeli.

**Kapatmak için:** `/organ mikrofon kapa`

**Olası sonuçlar:**
- **"PortAudio library not found"** — `sounddevice`'ın işletim
  sistemi bağımlılığı eksik (Linux'ta `apt install portaudio19-dev`
  gibi bir şey gerekebilir).
- **Mikrofona erişim izni istiyor/reddediliyor** — işletim sisteminin
  gizlilik ayarlarından izin ver.
- **Hiç tepki vermiyor (konuşuyorsun, hiçbir şey olmuyor)** — VAD
  eşiği donanımına göre çok yüksek olabilir; ne kadar sessiz/gürültülü
  bir ortamda olduğunu bana söyle.
- **Çok erken kesiyor / çok geç kesiyor** — sessizlik eşiği (1 sn)
  konuşma temponla uyuşmuyor olabilir, ayarlanabilir bir sabit.
- **Yanlış transkripsiyon** — bu `faster-whisper`'ın kendi kalitesiyle
  ilgili, organ mekanizmasıyla değil.

---

## 6. Kabul Sistemi — Elle Bir Dosya At

Bunu test etmenin en kolay yolu: `pluginler/not_defteri.py`'yi
kopyalayıp `kabul/` klasörüne farklı bir adla at (örn. `test_kabul.py`
— içindeki `ad =` alanını da değiştir ki çakışma olmasın), sonra:

```
/kabul
```

**Beklenen:** *"'test_kabul.py' → plugin olarak tanındı, kuruldu"*
demeli, dosya `kabul/`den `pluginler/`e taşınmalı. `kabul/`
boşalmalı.

**Bozuk bir dosyayla da dene** — örneğin içine `from core.dispatcher
import Dispatcher` gibi yasaklı bir import ekleyip aynısını yap:
**reddedilmeli**, dosya `kabul/`de kalmalı, sebebi ekranda görünmeli.

**Olası sonuçlar:**
- **"böyle bir sınıf yok" diyerek reddediyor** — `not_defteri.py`'yi
  kopyalarken `ad =` alanını değiştirmeyi unutmuş olabilirsin, kontrol
  et (asıl sorun bu değilse bana getir).
- **Hem `.py` hem `.html` taşınıyor** — Bölüm 71'in düzeltmesinin
  gerçek makinede doğru çalıştığının kanıtı.
- **Yalnızca `.py` taşınıyor, `.html` `kabul/`de kalıyor** — Bölüm
  71'in düzeltmesi bir şekilde tetiklenmemiş demektir, bunu mutlaka
  bana getir.
- **Yasaklı importlu dosya yine de kuruluyor** — bu ciddi bir güvenlik
  regresyonu olur, hemen bana getir.

---

## 7. Terminal Komutları

```
/plugin                    # kurulu plugin'leri listeler
/plugin metin_analiz bir iki üç
/organ                     # organları listeler
```

**Beklenen:** `/plugin metin_analiz bir iki üç` çıktısı `Kelime
sayısı: 3 / Satır sayısı: 1` olmalı (serbest metin `_metin` olarak
gidiyor).

**Olası sonuçlar:**
- **"kurulu plugin yok" diyor ama arayüzde görünüyorlar** — terminal
  oturumunun `parca_defteri`'si tarayıcıdakiyle aynı değil olabilir;
  gövdeyi yeniden başlatıp tekrar dene.
- **`/organ` boş liste veriyor** — hiç organ kurulu değilse (mikrofonu
  hiç açmadıysan bile listede görünmeli, yalnızca "kapalı" yazar) bu
  normal değil, bana getir.

---

## 8. Göz Organı (RF-DETR) — En Uzun Test

Bu, dışarıda (başka bir sohbette) yazdırılması gereken tek şey.

1. `GOZ_ORGANI.md`'yi (zip'in içinde) **`ORGAN_YAZMA.md` ile birlikte**
   dışarıdaki bir sohbete yapıştır (ikisi de gerekli).
2. Çıkan `organlar/goz.py` dosyasını gövdeye koy.
3. ```bash
   pip install rfdetr mss --break-system-packages
   ```
   (AMD GPU'ndaysan `torch`'un ROCm sürümünü ayrıca kurman gerekebilir
   — `GOZ_ORGANI.md` Bölüm 2'de not var. Kurulmazsa CPU'da çalışır,
   yalnızca yavaş.)
4. `/organ goz ac`, gövdeyi yeniden başlat.

**Beklenen:** Ekranda bir şey değiştikçe (yeni pencere, farklı
görüntü) gövde bunu fark edip *"Ekranda şunlar görünüyor: ..."*
diye bir mesaj düşürmeli — ama **seyrek**, her saniye değil (Bölüm
3'teki maliyet disiplini: yalnızca nesne kümesi değiştiğinde).

**Bilinen sınır:** bu, bu kutuda hiç kurulamadı (disk yetmedi),
yalnızca kaynak kodu doğrulandı. İlk gerçek koşumu bu olacak.

**Olası sonuçlar:**
- **`pip install rfdetr` diskte/zamanda çok uzun sürüyor** — `torch`
  büyük bir bağımlılık (birkaç GB); bu benim de bu kutuda kurulumu
  bitiremediğim yer, senin makinende daha rahat olmalı.
- **"model istemcisi yok" ya da benzer bir hata** — `RFDETRNano()`
  ilk çalıştırmada ağırlıkları internetten indiriyor, o an internet
  gerekiyor.
- **Hiç sinyal gelmiyor** — ya ekranda gerçekten tanınabilir bir nesne
  yok (kamera/masaüstü boşsa RF-DETR'nin COCO sınıfları — insan,
  bilgisayar, telefon vb. — hiçbirini görmüyor olabilir, bu normal),
  ya da tarama döngüsü hiç başlamamış — `/organ` ile "açık" yazıp
  yazmadığına bak.
- **Sürekli/çok sık sinyal geliyor (her birkaç saniyede bir)** —
  Bölüm 3'teki "yalnızca değişince bildir" mantığı beklendiği gibi
  çalışmıyor demektir, kılavuzun kodunda bir sorun var, bana getir.
- **AMD GPU'nda çok yavaş** — ROCm'li `torch` kurulu değilse CPU'ya
  düşer; `GOZ_ORGANI.md`'deki not bu yüzden var, ROCm kurulumunu dene.

---

## 9. Kılavuzları Dışarıda Sına

`NODE_YAZMA.md`, `PLUGIN_YAZMA.md`, `ORGAN_YAZMA.md` — üçü de hiç
dışarıda gerçekten kullanılmadı. Herhangi birini başka bir sohbete
yapıştırıp basit bir istek yaz (örn. *"panodaki metni büyük harfe
çeviren bir Node yaz"*), çıkan dosyayı ilgili klasöre (ya da emin
değilsen `kabul/`e) koy, dene.

**Aradığın şey:** çıkan kod hatasız çalışıyor mu, yoksa kılavuzda
eksik/yanlış bir şey mi var. İkinci durumda hangi kılavuzun neyi
eksik anlattığını bana getir — Bölüm 60'ta tam olarak bu şekilde
gerçek bir eksik bulunmuştu.

**Olası sonuçlar:**
- **Kod ilk seferde hatasız çalışıyor** — en iyi ihtimal, kılavuzun
  yeterince açık olduğunun kanıtı.
- **Kod çalışıyor ama `kabul/` onu reddediyor** — ya kılavuzun
  anlattığı bir kural yanlış uygulanmış (dışarıdaki modelin hatası),
  ya da kılavuzun kendisi yanlış bir kural anlatıyor (benim hatam) —
  ikisini ayırt etmek için reddedilme sebebini oku.
- **Kod çalışıyor ama beklenmedik bir şey yapıyor** (örn. Plugin yerine
  Node yazılmış) — dışarıdaki modelin kılavuzu nasıl yorumladığını
  bana getir, ifade belirsiz olabilir.
- **Dışarıdaki sohbet kılavuzu okumayı reddediyor/tuhaf davranıyor** —
  bu kılavuzların kendisiyle ilgili değil, o sohbetin kendi
  davranışıyla ilgili olabilir; ne dediğini bana getir.

---

## Bir Şey Bozuksa

`gunluk/` klasöründeki en taze oturum dosyasına bak — her adım saat
damgalı duruyor. Bana şunu getir: hangi adımı denedin, ne bekliyordun,
ne oldu, ve varsa `gunluk/`daki ilgili satırlar ya da tarayıcı
konsolundaki hata. Kod tarafında artık bilinen bir eksik yok — yani
bir şey bozulursa muhtemelen buraya kadar hiç görülmemiş, yeni bir
bulgu olacak.
