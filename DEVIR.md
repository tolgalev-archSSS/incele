# Sohbet Devri — Gövde Sistemi

Bu belge, konuşmayı yeni bir sohbette kaldığı yerden sürdürmek için
yazıldı. Kod anlatmaz; **nerede ne var, hangi karar neden verildi, şu
an nerede duruluyor** onu anlatır.

Devralan için tek cümlelik özet: *Gövde, yerel bir dil modeline
bağlanan, kendi kendine Node/organ/plugin yazabilen bir asistan
iskeletidir. Çalışıyor ve gerçek modelle sınandı.*

---

## 1. Nerede Duruyoruz

| | |
|---|---|
| Kod | ~14.000 satır Python, 102 dosya |
| Test | **512 test, hepsi geçiyor** (~65 sn) |
| Sürüm kontrolü | git, 24 commit |
| Ön yüz | Terminal + tarayıcı arayüzü |
| Gerçek model | **Sınandı** — Node yazımı çalışıyor |
| Kurulu parça | 12 Node, 2 plugin |

**Kanıtlanmış olan:** sistem kendi kendine çalışan Node yazabiliyor.
Dört farklı model, üç farklı görevde başarılı oldu.

**Kanıtlanmamış olan:** OCR (görme modeli gerekiyor). Genel web araması
artık sohbete bağlı (`nodes/internet_arastir.py`, Bölüm 56) ama kutuda
DuckDuckGo engelli olduğu için uçtan uca gerçek ağ isteğiyle kullanıcının
makinesinde henüz sınanmadı — sadece sahte veriyle birim testi yapıldı.

---

## 2. Mimari — Değişmeyen Omurga

```
Kullanıcı → Girdi kapısı → Pipeline (akış) → Model → Cevap
                              ↑
                            Slot: Dispatcher buraya takılı
```

**Bu omurga baştan beri değişmedi.** Tarayıcı arayüzü eklenirken akış
kodunda tek satır değişmedi — katman ayrımının gerçek olduğunun kanıtı.

### Dosya haritası (özet)

```
main.py, bootstrap.py          açılış; bootstrap sırası ÖNEMLİ
1234, baslat.sh                 tek komutla açılış kısayolu (Bölüm 78)
config.yaml                    insan yazar
ayarlar.yaml                   program yazar (git'te değil)

core/
  pipeline.py                  akış + kilit (tüm ön yüzler buradan geçer)
  model_client.py              TEK model kapısı, sağlayıcıdan bağımsız
  saglayicilar/ollama.py       motor (değiştirilebilir)
  dispatcher.py                üç yol: tetikleyici / eylem fiili / sohbet
  node.py, node_defteri.py     Node sözleşmesi ve keşfi
  node_yazar.py                şablonlu üretim (model JSON döndürür)
  node_uretim.py               /node yaz üretim hattı — DURUM MAKİNESİ
  node_yurutucu.py             Node'ları ayrı süreçte çalıştırır
  node_deneme.py               "çalışıyor mu" — 4 kademeli deneme
  plugin.py, parca_defteri.py  organ ve plugin keşfi
  arastirma.py                 hazır çözüm araması (GitHub + web)
  model_olcer.py               /model olc — hangi model hangi rolde
  gunluk.py, olay_akisi.py     oturum kaydı + arayüze canlı akış
  arayuz/                      tarayıcı arayüzü (sayfa + node ekranı)
  organlar/mikrofon.py         sürekli dinleyen organ örneği
  mcp/istemci.py               MCP JSON-RPC istemcisi (Bölüm 70)
  mcp/kopru.py                 MCP aracı -> Node çevirici (Bölüm 70)

nodes/ organlar/ pluginler/    kullanıcının/modelin yazdıkları
kabul/                          türü belirtilmemiş, dışarıdan gelen
                                 dosyalar buraya atılır (Bölüm 65)
core/kabul.py                   AST ile tür tespiti + doğruluk taraması
nodes_kurulu/ kurulmus_zipler/ kurulmuş olanlar + zip arşivi
gunluk/                        oturum günlükleri (her açılışta yeni)

kararlar.md                    55 bölüm — NEDEN öyle yapıldığı
GOVDE.md                       mimari + komut listesi
NODE_YAZMA.md                  Node yazım kuralları (model + insan okur)
PLUGIN_YAZMA.md                 Plugin yazım kuralları — önce ara, sonra sar (Bölüm 57)
ORGAN_YAZMA.md                  Organ yazım kuralları — iki tür, farklı kayıt (Bölüm 59)
GOZ_ORGANI.md                    Somut göz organı kılavuzu — RF-DETR, araştırıldı (Bölüm 61)
TEST_KILAVUZU.md                 Gerçek makinede sınama adımları (Bölüm 73)
```

---

## 3. Bu Konuşmada Ne Yapıldı

Kabaca kronolojik. Ayrıntı `kararlar.md`'de (bölüm numaraları verildi).

### 3.1 Denetim ve düzeltmeler (34-44)

Bağımsız bir denetim raporu yazıldı, 12 bulgu çıktı, hepsi kapatıldı:

- **B-01** Node'lar artık ayrı süreçte, zaman aşımıyla çalışıyor.
  Sonsuz döngü içeren bir Node gövdeyi kilitliyordu.
- **B-05** Kilit `Pipeline`'a taşındı — iki ön yüz aynı hafızaya
  korumasız erişiyordu.
- **B-03/07/08/09** zip bombası, çakışma önceliği, çıktı tavanı,
  kod tekrarı.
- **Oturum günlüğü** eklendi: `gunluk/YYYY-AA-GG_SSDD.md`, her adım
  saat damgalı.

### 3.2 Model seçimi ölçümle yapıldı (45-46)

`hafif: qwen3.5:9b` / `agir: qwen3.6:27b` **tahmindi ve yanlıştı.**
Ölçüm (RX 9070 XT, 16 GB VRAM):

| Model | Yerleşim | Karar | Kod |
|---|---|---|---|
| qwen2.5-coder:14b | %100 GPU | 1.6 sn | 0.8 sn |
| qwen3-coder:30b | %71 GPU | 1.9 sn | 1.1 sn |
| qwen3.5:9b | %100 GPU | **117 sn** | 3.6 sn |
| qwen3.6:27b | %77 GPU | **153 sn** | **83 sn** |

Üç ders:
1. `qwen3.6:27b` VRAM'e sığmıyor → Node yazımının dakikalar sürmesinin
   sebebi buydu.
2. **Yavaşlık yetenek göstergesi değil** — MoE modeller hem büyük hem
   hızlı olabiliyor.
3. Bir model sohbette hızlı, JSON modunda yavaş olabiliyor.

**Bugünkü seçim: `hafif: qwen2.5-coder:14b`, `agir: qwen3-coder:30b`.**

`/model olc` komutu bunu gövdeye kalıcı olarak aldı: ölçer, rol önerir,
güncellemeyi sorar, gereksiz modeller için `ollama rm` komutu verir
(asla kendisi silmez).

### 3.3 Node yazımı gerçekten çalışıyor (37, 49)

`agir_model_karsilastir.py` ile ölçüldü. Dört koşu:

| | gpt-oss:20b | qwen2.5-coder:14b |
|---|---|---|
| Başarı | 3/3, 1/3, 3/3, 1/3 | **3/3, 3/3, 3/3** |
| Süre | 133–248 sn | **37–60 sn** |

Üretim hattı: çözümle → (gerekirse) hazır çözüm ara → yaz → **ayrı
süreçte 4 kademeli dene** → türe göre teslim et.

### 3.4 Tür belirleme ve teslim (49-50)

Kullanıcı node/organ/plugin ayrımını **bilmek zorunda değil**:

| Tür | Ölçüt | Klasör |
|---|---|---|
| node | girdi alır, işi bitirir | `nodes/` |
| organ | kimse istemeden sinyal üretir | `organlar/` |
| plugin | birkaç parçayı bir arada sunar | `pluginler/` |

Üçü de aynı sök-tak sistemini paylaşıyor (`parca_defteri.py`).

### 3.5 Arayüz (35, 47, 51)

- Panelli sayfa: üst / sol (meslek menüleri) / orta (sohbet) / sağ
  (form) / alt (giriş + iki işaret kutusu)
- **Node ekranı** ayrı pencerede, üç sekme: Node / Organ / Plugin
- **İç ses**: gövde ne yapıyorsa saat damgalı akıyor
- **node yaz** / **derin ara** işaret kutuları
- Plugin **iki yerde birden** görünebilir: araç menüsü + üst menü

### 3.6 Hazır çözüm araması (49, 54)

Node yazmadan önce "bu zaten var mı?" diye sorar.

- Kaynak: GitHub API (anahtarsız). `derin ara` işaretliyse + genel web
  (DuckDuckGo).
- **Küçük işte aranmaz** (`ARAMA_ESIGI = 2`): kelime sayan bir Node
  için internete çıkmak yalnızca yavaşlatır.
- Adaylar değerlendirilip **tavsiye** verilir; çıktı `⭐ puan / ✅
  karşıladıkları / ❌ karşılamadıkları / ➕ ekstra` biçiminde.
- Birden fazla aday seçilebilir; seçilenler **sarmalanır**.

---

### 3.7 Sohbette internet araması bağlanmadı, sonra düzeltildi (56)

Kullanıcı gerçek makinesinde sohbette "internete bağlan, X'i araştır"
dedi; gövde sohbete düştü, model "internete bağlı değilim" dedi ve
kendini "GPT-4" olarak tanıttı. Üç ayrı kök sebep vardı:

1. `WebKaynagi` yalnızca Node yazımının ön kontrolünde bağlıydı,
   sohbetten çağrılabilecek bir Node yoktu → `internet_arastir` eklendi.
2. Dispatcher `"araştır"` fiilini tanımıyordu (`"ara"` kökü
   `"ştır"` ekini karşılamıyordu) → `config.yaml`'a eklendi.
3. `SYSTEM_PROMPT` bayattı: "hiçbir yeteneğin yok" diyordu ve modele
   kimlik vermiyordu → güncellendi.

Ayrıntı ve ölçüm `kararlar.md` Bölüm 56'da. **Açık kalan:** gerçek ağ
isteğiyle, kullanıcının makinesinde uçtan uca henüz görülmedi (bkz.
Bölüm 6, madde 4).

### 3.8 Plugin yazma kılavuzu (57)

Dışarıdan bir sohbete yapıştırılıp Gövde için plugin yazdıracak
kendi kendine yeten bir belge istendi: `PLUGIN_YAZMA.md`. Önce
GitHub'da (gerekirse webde) hazır çözüm arar, en iyi 5 adayı
⭐/✅/❌/➕ biçiminde puanlayıp sunar, kullanıcı seçince plugin haline
getirir. İki önemli bulgu:

1. Üçüncü taraf kodu doğrudan Plugin'e değil, onu sarmalayan bir
   **Node**'a yazdırıyor — Node'un ayrı süreç/zaman aşımı koruması var,
   Plugin'in yok.
2. **`Plugin.calistir()` şu an hiçbir yerden çağrılmıyor** — ne
   Dispatcher, ne arayüz, ne terminal. Plugin sistemi yalnızca
   "keşfet ve listele" aşamasında. Bu, `PLUGIN_YAZMA.md`'nin ürettiği
   kodun eksiği değil, gövdenin kendi eksiği (bkz. Bölüm 6).
   **Güncelleme:** bu, 3.9'da (Bölüm 58) kapatıldı.

### 3.9 Plugin çalıştırma katmanı bağlandı (58)

3.8'de bulunan açığın devamı: önce tasarım konuşuldu (organ mı,
Dispatcher adaylığı mı — bkz. kararlar.md 58.1), sonra iki yol
uygulandı: menüden elle (`arayuz.plugin_calistir`, `/api/plugin`) ve
sohbetten doğal dille (Dispatcher'ın aday havuzuna Node'la birlikte
girdi, `_adaylar`/`_parca_bul`/`_parca_calistir`). Plugin'in kendisi
hâlâ ayrı süreçte çalışmıyor — ama çağırdığı Node'lar B-01 korumasıyla
çalışıyor, sandık orada duruyor. Organ deseni (kendiliğinden tetiklenen
plugin) bilinçli olarak ertelendi, somut bir ihtiyaç çıkmadı.

10 yeni test + sahte model/gerçek Node'la manuel uçtan uca doğrulama.
Kullanıcının gerçek gövdesinde denemesi için `pluginler/metin_analiz.py`
eklendi (model çağırmayan, deterministik bir test plugin'i).

**Açık kalan:** terminalde `/plugin` komutu yok; gerçek makinede henüz
denenmedi.

### 3.10 Organ yazma kılavuzu (59)

`ORGAN_YAZMA.md` yazıldı — dışarıdan bir sohbete yapıştırılıp organ
yazdıracak, `NODE_YAZMA.md`/`PLUGIN_YAZMA.md`'nin devamı. Kod okunurken
iki tür organ olduğu netleşti: **sürekli dinleyen** (`GirdiOrgani`,
`organlar/` klasörüne atınca otomatik keşfediliyor, Node/Plugin'le aynı
desen) ve **sorulunca bakan** (`SlotHandler`, otomatik keşif YOK,
`bootstrap.py`'ye elle `register_slot_handler(...)` eklenmesi gerekiyor
— bugün tek örneği Dispatcher'ın kendisi). Kılavuz bu ayrımı en başta
netleştiriyor.

İki bulgu: `/organ <ad> ac` komutu yalnızca gövdeyle gelen sabit
listeye (`core.girdi.KAYIT`) bakıyor, `organlar/`den taranan dışarıda
yazılmış bir organı açmaya izin vermiyor (bootstrap kendisi doğru
bağlıyor, yalnızca açma komutu eksik — geçici çözüm `ayarlar.yaml`'a
elle yazmak). Ayrıca `GOVDE.md` Bölüm 10.3 hâlâ "mikrofon organı
yazılmadı" diyordu — Bölüm 43'te üç oturum önce yazılmıştı, düzeltildi.

**Açık kalan:** `/organ` komutunun `parca_defteri.organlar`'a da
bakması gerekiyor — düzeltilmedi, bilinçli ertelendi (yalnızca kılavuz
istendi).

### 3.11 Kılavuz denetimi, göz organı, lisans netliği (60-63)

Kullanıcı doğrudan sordu: "kılavuzlar sıkı mı, güveniyor musun?"
Denetlendi, iki gerçek şey çıktı (60): `modele_sor`'un arayüz
köprülerinde (`_modele_sor`, `_plugin_baglam`) `resimler` parametresi
eksikti — Dispatcher yolunda vardı, tutarsızdı, düzeltildi + 2 test.
`PLUGIN_YAZMA.md` `girdi`/`baglam` API'sini hiç öğretmiyordu, Bölüm
7.5 eklendi.

`GOZ_ORGANI.md` yazıldı (61): ekranı RF-DETR ile izleyip yalnızca
görülen nesne kümesi değiştiğinde haber veren, yalnızca gözlemleyen
(eylemde bulunmayan) bir organ kılavuzu. `rfdetr` paketi bu kutuda tam
kurulamadı (disk) ama kaynak kodu (`pip download --no-deps`, 486 KB)
indirilip API gerçekten doğrulandı — tahmin edilmedi.

Kullanıcı lisans/sansür ayrımı istedi (62): lisans notu (AGPL/GPL
kişisel kullanımda dağıtım tetiklemez) kabul edilip kılavuzlara
eklendi; "dışarıdaki AI'ın güvenlik kurallarını atlat" isteği
reddedildi — hangi model okursa okusun.

`GOZ_ORGANI.md`'nin kararı yeterince net değildi, YOLO hâlâ bir
alternatifmiş gibi duruyordu (63) — açılış yeniden yazıldı, karar
(RF-DETR Nano) tek cümlede en başta, karşılaştırma katlanmış halde
arkada.

**Açık kalan:** bu kılavuzlarla gerçekten dışarıda bir organ/plugin
hiç üretilip denenmedi; RF-DETR'in AMD GPU'da (ROCm) gerçek hızı
ölçülmedi.

### 3.12 Sistem gözden geçirmesi — yeni bir açıdan tarandı (64)

"Sistemi gözden geçir" istendi. Önceki bulguları tekrarlamak yerine
yeni bir açı kullanıldı: `core/*.py` ↔ `tests/test_*.py` eşleştirmesi.
İki bootstrap-kritik modülün (`health_check.py`, `logging_setup.py`)
sıfır testi olduğu bulundu, 12 test eklendi (442'ye çıktı).

Ayrıca `GOVDE.md`'de iki yeni bayat nokta bulundu (Bölüm 16'da Plugin
hiç yoktu; Bölüm 8.1 hâlâ "Dispatcher'ı bekliyor" diyordu, üç
oturumdan eskiydi) ve `HELP_TEXT`'te Plugin'in hiç geçmediği — üçü de
düzeltildi.

**Bilerek ertelenen madde kalmadı** — `/organ <ad> ac`'ın sabit
listeye bakması Bölüm 67'de, terminalde `/plugin` komutunun olmaması
Bölüm 69'da düzeltildi.
**Yeni bulunan (o zaman ele alınmamış, sonra çözüldü):** `core/mcp/`
(500 satır) `kararlar.md`'de kendine ait bir "neden" bölümüne sahip
değildi — Bölüm 70'te kapatıldı.

### 3.13 Kabul sistemi, menü entegrasyonu, plugin künyesi (65)

Dört istek: (1) dışarıda yazılan Organ/Plugin dosyasını otomatik tür
tespitiyle kabul eden bir sistem, (2) Plugin'in sol panel menüsünde
görünmesi, (3) her plugin'in düzenlenebilir bir menü künyesi, (4)
plugin'in kendi arayüzü varsa popup açması.

Uygulamaya geçmeden önce bir ön-koşul eksikliği bulundu: `menuler()`
(sol panel) yalnızca Node'a bakıyordu, Plugin'in `menu` alanı doluysa
bile hiç görünmüyordu — önce bu düzeltildi, yoksa 2 ve 3 hiçbir yerde
görünmeyen bir özellik olarak kalırdı.

`core/kabul.py` yazıldı: `core/node_yazar.py`'nin AST-tabanlı, KOD
ÇALIŞTIRMAYAN denetim disiplini (`statik_denetim`) üçe genelleştirildi
— bir dosyanın Node mu Plugin mi Organ mı olduğu taban sınıf adından
tespit ediliyor, o türün sözleşmesine göre denetleniyor (ad deseni,
zorunlu metot, yasaklı importlar). `kabul/` klasörü bootstrap'ta diğer
taramalardan ÖNCE taranıyor, geçerli dosya doğru klasöre taşınıyor,
geçersiz olan sebebiyle birlikte yerinde kalıyor. `/kabul` komutu
eklendi.

Plugin menü künyesi (`<ad>.menu.json`) her kayıtta otomatik
oluşuyor/uygulanıyor; yeni menü adı sorunsuz kabul ediliyor çünkü
`menuler()` zaten sabit bir kategori listesi tutmuyor.

Plugin'in kendi arayüzü için yalnızca backend kuruldu
(`arayuz_dosyasi`, `/api/plugin/arayuz`, yol kaçışı koruması) —
frontend (957 satırlık `sayfa.html`/`nodeler.html`, bu oturumda hiç
okunmadı) bilerek bağlanmadı, kör bir değişiklik riske değmezdi.

25 yeni test (467'ye çıktı).

**Devamı (66):** `sayfa.html` okunup frontend gerçekten bağlandı.
Okurken bir kod hatası çıktı: `aracCalistir` Plugin'i hiç tanımıyordu,
her zaman `/api/node`'a gidiyordu — Bölüm 65.1'in menü düzeltmesi
Plugin'i GÖRÜNÜR yapmıştı ama TIKLANINCA çalışmıyordu. İkisi birden
düzeltildi: `aracCalistir` artık `node.tur`'a göre doğru uç noktaya
gidiyor, `aracSec` kendine has arayüzü olan plugin'ler için popup açan
bir "Aç" düğmesi gösteriyor. JS sözdizimi `node --check` ile, servis
edilen sayfa gerçek bir HTTP isteğiyle doğrulandı. 3 yeni test
(470'e çıktı).

### 3.14 `/organ <ad> ac` sabit liste boşluğu kapatıldı (67)

Bölüm 59'da bulunmuş, Bölüm 64 ve 65'te "bilinçli ertelendi" diye
tekrarlanmış boşluk: `/organ <ad> ac` yalnızca `core.girdi.KAYIT`
(mikrofon gibi gövdeyle gelenler) tanıyordu, `organlar/` klasöründen
taranan (dışarıda yazılmış) bir organı "diye bir organ yok" diye
reddediyordu — bootstrap onu doğru bağlasa bile. Kabul sistemini
(Bölüm 65) yarım bırakan tam olarak buydu: bir organ `kabul/` ile
kurulabiliyor ama açılamıyordu.

`_tum_organ_adlari()` eklendi (`ORGAN_KAYIT` + `parca_defteri.organlar`
birleşimi), `_organ_eksigi` `defterden_organ`'a düşecek şekilde
instance metoda çevrildi (artık dışarıda yazılan organın KENDİ
`bagimliliklari_dene()`'si çağrılıyor, sabit listedekiler için
kullanılan `organ_olustur` değil). `ORGAN_YAZMA.md`/`GOZ_ORGANI.md`'deki
artık geçersiz `ayarlar.yaml` geçici çözüm notları kaldırıldı; yol
boyunca `ORGAN_YAZMA.md`'nin giriş tablosundaki yanlış bir bölüm
numarası da (Bölüm 5 yerine 6) düzeltildi. 3 yeni test (472'ye çıktı).

### 3.15 OCR'ın menüden çalışmadığı varsayımı yanlıştı (68)

"Uzun olanlardan devam et" ile `/api/node`/`/api/plugin`'in görsel
yükleme desteklememesi ele alınacaktı — ama kod okununca (`nodes/
resim_metne.py`) varsayım çürüdü: Node görseli bir `dosya_yolu`
parametresinden DİSKTEN kendisi okuyor, HTTP üzerinden yüklemeye hiç
gerek yok. Gerçek `NodeYurutucu` + gerçek `resim_metne` + sahte ama
doğru-davranan bir `model_client` ile uçtan uca doğrulandı — alt
süreç sınırını aşıp doğru baytlarla `gorsel_sor`'a ulaştığı görüldü.
`tests/test_ocr_menu.py` (3 test), `DEVIR.md`'nin OCR satırı
düzeltildi. 475'e çıktı.

### 3.16 Terminalde `/plugin` komutu (69)

Son bilerek-ertelenen madde kapatıldı. Gerekçe: `tetik_ifadesi` boş
bırakılmış (yalnızca menüden çalışsın diye tasarlanmış) bir plugin,
tarayıcı arayüzü hiç açılmamış bir terminal oturumunda tamamen
ulaşılamaz kalıyordu. `/plugin` (liste) ve `/plugin <ad> [...]`
(çalıştırma — `anahtar=değer` ya da serbest metin) eklendi.
Çalıştırma, `Arayuz.plugin_calistir()`'i sunucuyu başlatmadan yeniden
kullanıyor; `/arayuz` zaten açıksa onu tekrar kurmuyor (testte
doğrulandı). 8 yeni test, 483'e çıktı. Geriye yalnızca `core/mcp/`'nin
belgelenmemiş olması kaldı.

### 3.17 `core/mcp/` belgelendi (70)

Son madde kapatıldı — ama beklenenden farklı biçimde. 502 satır
(`istemci.py` + `kopru.py`) baştan okundu: MCP sunucularına SDK
bağımlılığı eklemeden (yalnızca `subprocess`+`json`, stdio üzerinden
JSON-RPC) bağlanan, araçlarını otomatik Node'a çeviren, yazma yetkili
araçları varsayılan kilitleyen (sezgisel sınıflandırıcı, emin
olunamayan da yazma sayılır), gizli bilgiyi asla dosyaya yazmayan
(`$AD` ile ortamdan okur) olgun bir alt sistem olduğu görüldü.

Asıl bulgu: kod zaten `tests/test_mcp_nodeyazar.py`'de **25 testle**
sınanmıştı — gerçek bir test MCP sunucusuna karşı, stdio/JSON-RPC
protokolü uçtan uca. Eksik olan kod değil, yalnızca `kararlar.md`
kaydıydı. Bölüm 70 bu kaydı tutuyor.

**Kod tarafında artık açık madde kalmadı.**

### 3.18 Kabul sistemi yardımcı dosyayı unutuyordu (71)

Popup'ı gerçekten deneyecek bir test dosyası hazırlanırken bulundu:
`arayuz_dosyasi` dolu bir plugin `kabul/`e konursa, `.py` doğru
klasöre taşınıyordu ama yanındaki `.html` `kabul/`de unutuluyordu —
"Aç" düğmesi "bulunamadı" hatası verirdi. `KabulSonucu.yardimci_dosya`
eklendi, `tara_ve_yerlestir` artık ikisini birlikte taşıyor (yardımcı
eksikse engellemiyor, yalnızca loglayıp normal form olarak kuruyor).
2 yeni test, 485'e çıktı. İki ayrı özelliğin (kabul + kendi arayüzlü
plugin) kesişimi, ikisi ayrı test edildiği için daha önce hiç
görünmemişti.

### 3.19 Popup hiç tetiklenemezdi (72)

`not_defteri.py`+`.html` (kendine ait popup arayüzü olan bir test
plugin'i, kullanıcının gerçek tarayıcısında deneyebilmesi için)
gerçek bir sunucuyla uçtan uca denenirken bulundu: sol paneli
besleyen `menuler()` `ozel_arayuz` alanını hiç göndermiyordu — Bölüm
66'daki popup tetikleyicisi bu alana bakıyor, yani **hiçbir zaman
gerçek olamazdı**. Bölüm 66'nın "gerçek sunucuyla doğrulandı" iddiası
doğruydu ama eksikti: sayfanın kendisi doğrulanmıştı, sayfanın
döndürdüğü VERİNİN doğruluğu doğrulanmamıştı.

Tek satırlık düzeltme + kalıcı regresyon testi
(`TestMenu.test_menu_plugin_ozel_arayuzu_dogru_bildirir`). Üç adımda
(menü verisi → HTML servisi → gerçek çalıştırma) uçtan uca yeniden
doğrulandı. 486'ya çıktı.

`pluginler/not_defteri.py`+`.html` kullanıcıya teslim edildi —
gerçek tarayıcıda popup'ı denemesi için.

### 3.20 Gerçek makine testi — üç kritik hata bulundu (75-78)

Kullanıcı ilk kez gerçek makinesinde denedi. Üç şey benim "sınadım,
çalışıyor" dediğim ama gerçekte kırık olan yer çıktı — üçü de sahte
model/sahte tarayıcıyla test etmenin ulaşamadığı yerlerdi:

1. **Tarayıcı sohbetinde slash komutları hiç çalışmıyordu** (75) —
   `Arayuz.sohbet()` `_handle_command()` katmanını hiç görmüyordu,
   doğrudan modele gidiyordu. `komut_calistir_ve_yakala` köprüsü
   eklendi, 7 test.
2. **OCR gerçek `llava` ile 400 Bad Request veriyordu** (76) —
   `resim_metne.agirlik = "hafif"` idi, kullanıcının `agir`e koyduğu
   görme modelini hiç kullanmıyordu. `agir`e çevrildi, kavramsal
   boşluk (hafif/agir ≠ görme yeteneği) not düşüldü.
3. **Üst menüdeki plugin tıklaması çalışmıyordu** (77) — Bölüm
   58-öncesi bir fonksiyon (`sendPluginMesaj`) hâlâ oradaydı,
   Araçlar panelinin `aracSec`/`aracCalistir`'inden habersizdi.
   Düzeltilirken `_plugin_listesi()`nin `tur`/`etiket` taşımadığı
   (Bölüm 66'nın aynı hatası, farklı veri kaynağı) da bulundu.

Ayrıca `./1234` (78) eklendi — venv/ollama/main.py/`/arayuz` dört
elle adımını tek komuta indiren kısayol.

**Aynı geri bildirimde çok daha büyük istekler de geldi** (kabul
sistemine zip desteği + iki aşamalı kurulum, plugin'lerin kendi
klasöründe paketlenmesi, arayüz yeniden tasarımı, arama sonuçlarının
tamamının gösterilmesi, model seçiminin arayüzden yapılabilmesi) —
bunlar bu oturumda ele alınmadı, kapsamları büyük, ayrı bölümler
gerektiriyor.

### 3.21 Arama belirsizliği düzeltildi (79)

"En mantıklısından başla" denince arama hatası seçildi — kullanışlılık
değil doğruluk sorunu olduğu için (yanlış kişiye ait bilgiyi doğru
kişininmiş gibi sunmak). `internet_arastir`'in prompt'una "birden
fazla farklı kişi/varlık eşleşirse hepsini ayır, tek birini seçip
kesinmiş gibi sunma" kuralı eklendi. `derin` parametresi eklendi —
Dispatcher "derin araştır" dendiğinde 12 sonuç ister (normalde 5).

Node'un Bölüm 56'dan beri hiç testi olmadığı bulundu, 9 test eklendi.
Dispatcher üzerinden uçtan uca doğrulandı (sahte Karar Modu `derin:
"evet"` döndürünce, Node gerçekten 12 sonuç istedi). 503'e çıktı.

### 3.22 Arayüzden model değiştirme (80)

"En mantıklıdan devam et" ile üst çubuktaki hafif/ağır rozetleri
tıklanabilir yapıldı — kurulu modelleri listeleyen bir `<select>`e
dönüşüyor, seçim `POST /api/model` ile hem anında hem kalıcı
uygulanıyor. Terminaldeki `/model` komutunun aynı mantığı (kısmi ad
eşleşmesi dahil) `Arayuz` sınıfına taşındı, kod tekrarı değil.

Gerçek sunucuyla uçtan uca doğrulandı. Test yazarken kendi test
dosyasında iki hata bulundu (girinti hatası, `port=0`'ın gerçek
bağlanan portu yansıtmaması) — ikisi de düzeltildi. 512'ye çıktı.

## 4. Yerleşik İlkeler (bunlara aykırı iş yapma)

Bunlar konuşma boyunca defalarca sınandı ve tutarlı biçimde uygulandı:

1. **Ölç, tahmin etme.** Model seçimi, VRAM, hız — hepsi ölçümle
   belirlendi. "Bu daha iyidir" cümlesi bir ölçüme dayanmalı.
2. **Nesnel sert, sezgisel yumuşak.** Yanlış pozitif üretmeyen
   kontroller engeller; tahmine dayalı olanlar yalnızca uyarır.
3. **Sistem seçmez, tavsiye eder.** Hazır çözüm, model rolü, silme —
   karar kullanıcınındır.
4. **Hiçbir şey sessizce silinmez.** Kaldırma = geri alınabilir taşıma.
5. **Bozuk parça gövdeyi düşürmez.** Reddedilir, sebebi görünür.
6. **Kullanıcı dosyasına dokunulmaz.** Arayüz tercihi `ayarlar.yaml`'a
   yazılır, Node/plugin dosyasına değil.
7. **Karar kaydı tutulur.** `kararlar.md`'ye yalnızca ne yapıldığı
   değil, **neyin neden yapılmadığı** da yazılır.
8. **Basitlik varsayılan konumdur.** Aşırı mühendisliğe karşı.

---

## 5. Gerçek Kullanımdan Öğrenilenler

Bunlar 418 testin **hiçbirinde görünmüyordu** — hepsi gerçek istek +
gerçek model birleşiminden doğdu. (Bölüm 53-55)

| Hata | Sebep |
|---|---|
| Orta panel kaydırılmıyordu | grid/flex `min-height: auto` tuzağı |
| "Bir sistem" isteği 15 Node'a bölündü | kapsam sınırı yoktu |
| Arama alakasız sonuç verdi | tek kelime eşleşmesi yeterliydi |
| Aday seçimi anlaşılmadı | tıklanabilirlik görünmüyordu |
| Sohbette iç ses yoktu | yalnızca üretimde akıyordu |
| "Zaten var" gizliydi | Yaz düğmesi yine de duruyordu |

**Ders:** sahte model her zaman makul çıktı verir. Gerçek kullanım
başka bir test türüdür.

---

## 6. Açık Kalanlar

### Kod tarafında

| Konu | Durum |
|---|---|
| **Kabul sistemi zip desteklemiyor, tek adımlı** | Kullanıcı isteği (Bölüm 75-78 geri bildiriminde): zip kabul etmeli, içindekileri türe göre ayırmalı ama OTOMATİK kurmamalı — kullanıcı ayrıca "yükle" demeli. Ayrıca işlenen zip arşive taşınmalı. Büyük bir tasarım değişikliği, henüz başlanmadı. |
| **Kendi arayüzü olan plugin'ler klasörde paketlenmeli** | `pluginler/` şu an düz dosya yapısı; kullanıcı çok-dosyalı plugin'lerin (örn. `not_defteri.py`+`.html`) kendi klasöründe tutulmasını, o klasördeki bir dosyanın Node gibi kullanılabilmesini istiyor. Henüz başlanmadı. |
| **Arayüz tasarımı** | Kullanıcı "çok karışık duruyor, modern yap" dedi. Henüz başlanmadı. |
| **Arama tek sonuç gösteriyor — çözüldü** | Bölüm 79'da düzeltildi. Gerçek kullanımda bulundu: "Tolga Tandoğan" araması 6 farklı LinkedIn profilini tek kişiymiş gibi sundu. Prompt'a "birden fazla farklı eşleşme varsa hepsini ayır" kuralı eklendi, `derin` parametresi eklendi (Dispatcher "derin araştır" dendiğinde 12 sonuç ister, normalde 5). 9 yeni test (Node'un hiç testi yoktu), Dispatcher üzerinden uçtan uca doğrulandı. **Doğrulanmayan:** gerçek modelin talimatı ne kadar iyi izlediği. |
| **Model seçimi arayüzden — çözüldü** | Bölüm 80'de eklendi. Üst çubuktaki hafif/ağır rozetleri artık tıklanabilir, kurulu modelleri listeleyip seçim değiştiriyor. Terminaldeki `/model hafif|agir <ad>` ile aynı mantık (kısmi ad eşleşmesi, kalıcı yazma). 9 yeni test, gerçek sunucuyla uçtan uca doğrulandı. |
| **`not_defteri` notu kalıcı tutmuyor** | Popup her açılışta sıfırlanıyor — demo'nun kendi eksikliği, Bölüm 65-66'nın kanıtladığı mekanizmayı etkilemiyor. |
| **OCR dosya yolu yazmak pratik değil** | Kullanıcı geri bildirimi — tam yol yazmak yerine daha kolay bir seçim yolu istiyor. Henüz başlanmadı. |
| **B-02 kum havuzu** | Bilinçli kabul edilmiş risk. Üretilen kod kullanıcının yetkileriyle çalışıyor. Ayrı süreç *kuşatma* sağlıyor ama yalıtım değil. Node paylaşımı başlarsa kritikleşir. |
| `kod.dizin` | Ayarsız — `kod_yaz` Node'u çalışmıyor. Kullanıcının kararı. |
| Web araması | Sohbete bağlandı (`internet_arastir`, Bölüm 56), sahte veriyle birim testi geçti. **Gerçek ağ isteğiyle kullanıcının makinesinde henüz sınanmadı** (kutuda DuckDuckGo engelli). |
| OCR (`resim_metne`) | Bölüm 68'de düzeltildi: **menüden çalışması artık doğrulandı** — gerçek alt süreçle (NodeYurutucu), sahte ama doğru-davranan bir model_client'le uçtan uca test edildi (3 test). Önceki "`/api/node` görsel yüklemeyi desteklemiyor, o yüzden OCR çalışmaz" varsayımı **yanlıştı** — Node görseli dosya yolundan kendisi okuyor, HTTP üzerinden yüklemeye hiç gerek yok. **Hâlâ denenmeyen tek şey:** gerçek görme yeteneği olan bir modelle (`ollama pull llava` vb.) gerçek sonuç kalitesi. |
| **Plugin çalıştırma katmanı bağlandı** | Bölüm 58'de çözüldü. Üç yol var: menüden elle, sohbetten doğal dille (Dispatcher), ve **artık terminalden de** (`/plugin`, Bölüm 69). 18 testle doğrulandı, ayrıca sahte model + gerçek Node çalıştırmayla manuel uçtan uca sınandı. **Eksik kalan:** gerçek gövdede (kullanıcının kendi makinesinde) henüz denenmedi — `pluginler/metin_analiz.py` bu amaçla eklendi. |
| **`/organ <ad> ac` artık `organlar/`den taranan organları da tanıyor** | Bölüm 59'da bulunmuş, üç kez ertelenmişti; Bölüm 67'de düzeltildi. `_organ_eksigi` artık `defterden_organ`'a düşüyor (dışarıda yazılan organın kendi `bagimliliklari_dene()`'si çağrılıyor), `_tum_organ_adlari()` `ORGAN_KAYIT` + `parca_defteri.organlar`'ı birleştiriyor. 3 yeni test. `ORGAN_YAZMA.md`/`GOZ_ORGANI.md`'deki artık geçersiz `ayarlar.yaml` geçici çözüm notları kaldırıldı. |
| **SlotHandler organı otomatik keşfedilmiyor** | Bölüm 59'da netleştirildi (hata değil, tasarım): "sorulunca bakan" organ türü (`core/slot.py`) `organlar/` taramasına hiç girmiyor, yalnızca `pipeline.register_slot_handler(...)` ile elle bağlanıyor. `ORGAN_YAZMA.md` Bölüm 6 bunu açıkça belirtiyor. |
| **`modele_sor`'un `resimler` desteği menüden eksikti** | Bölüm 60'ta bulundu ve düzeltildi. Dispatcher yolu görsel destekliyordu, arayüzün iki bridge'i (`_modele_sor`, `_plugin_baglam`) desteklemiyordu — dışarıda yazılan bir Node/Plugin menüden görsel geçmeye çalışsa `TypeError` alırdı. İkisi de düzeltildi, 2 yeni test. **Hâlâ eksik olan:** `/api/node` ve `/api/plugin` uç noktaları görsel YÜKLEMEYİ kabul etmiyor — menüden gerçek bir görsel göndermek bugün mümkün değil, yalnızca sinyal tutarlılığı sağlandı. |
| **`PLUGIN_YAZMA.md` `girdi`/`baglam` API'sini öğretmiyordu** | Bölüm 60'ta bulundu ve düzeltildi (Bölüm 7.5 eklendi). `NODE_YAZMA.md`'nin tersine, en temel çağrılar (`girdi.parametre`, `baglam.modele_sor`) hiç belgelenmemişti. |
| **`health_check.py` / `logging_setup.py` sıfır testliydi** | Bölüm 64'te bulundu ve düzeltildi. İkisi de bootstrap-kritik (biri gövdenin hiç açılmamasına, diğeri hiç log tutmamasına yol açabilir) ama 442 testin hiçbiri onlara dokunmuyordu. 12 test eklendi. |
| **`core/mcp/` artık gerekçeli** | Bölüm 64'te bulunmuştu, Bölüm 70'te kapatıldı. 502 satır baştan okundu: MCP araçlarının Node'a otomatik çevrilmesi, yazma araçlarının varsayılan kilitli olması (sezgisel sınıflandırıcı, emin olunamayan da yazma sayılır), gizli bilgi asla dosyaya yazılmaması (`$AD` ile ortamdan okunur), her sunucunun varsayılan kapalı olması. Bulgu: kod zaten **25 testle** (gerçek bir test MCP sunucusuna karşı, stdio/JSON-RPC uçtan uca) sınanmıştı — eksik olan yalnızca kararlar.md kaydıydı, kod eksiği değildi. |
| **Plugin'in kendi arayüzü — artık uçtan uca bağlı ve veri akışı doğrulandı** | Bölüm 65-66'da backend+frontend kuruldu, Bölüm 72'de kritik bir eksik bulundu: `menuler()` `ozel_arayuz` alanını hiç göndermiyordu, yani popup tetikleyicisi hiçbir zaman gerçek olamazdı — düzeltildi. Şimdi üç adım da (menü verisi, HTML servisi, gerçek çalıştırma) gerçek sunucuyla doğrulandı. `pluginler/not_defteri.py`+`.html` kullanıcıya teslim edildi. **Test edilmeyen tek şey:** gerçek tarayıcıda tıklama deneyiminin görsel/duyusal tarafı (kutuda tarayıcı yok) — veri akışının kendisi artık kanıtlı. |
| **Kabul sistemi (`kabul/`) hiç gerçek dosyayla denenmedi** | Bölüm 65'te yazıldı, 15 testle doğrulandı, ama dışarıda gerçekten üretilmiş bir Organ/Plugin dosyasıyla uçtan uca hiç sınanmadı (kutuda dışarıdaki sohbete erişim yok). |

### Ölçülmeyi bekleyen sorular

1. **Koşullu eleştirmen** (Bölüm 52.3): `agir` Node'larda ikinci bir
   göz deneme sayısını düşürür mü, yoksa yalnızca süreyi mi artırır?
2. **`node_yaz` Node'u vs `/node yaz` komutu** (Bölüm 48): ikisi de
   kurulu, hangisi daha iyi Node üretiyor?
3. **Tür belirleme prompt'u** (Bölüm 53.5): "bilgisayarı kontrol eden
   sistem" isteği 15 Node'a bölünmüştü. Kapsam denetimi bunu dolaylı
   düzeltti ama prompt'un kendisi gerçek modelle sınanmadı.
4. **`internet_arastir` gerçek koşumda** (Bölüm 56): ön eleme ve fiil
   eşleşmesi ölçüldü, sahte veriyle birim testi geçti — ama gerçek
   DuckDuckGo isteğiyle, gerçek modelin Karar Modu'nda bu Node'u seçip
   `sorgu` parametresini doğru doldurduğu kullanıcının makinesinde
   henüz görülmedi.

---

## 7. Devralan İçin İlk Adımlar

```bash
cd govde
source .venv/bin/activate
python3 -m unittest discover -s tests    # 512 geçmeli
ollama serve
python3 main.py
```

Sonra `/arayuz` — tarayıcı kendiliğinden açılır.

**Kısayol (Bölüm 78):** kurulum bir kere yapıldıktan sonra, yukarıdaki
dört adım yerine tek satır: `./1234` (venv'i aktive eder, ollama'yı
gerekirse başlatır, `/arayuz`'ü otomatik tetikler).

**Sınamak için:** `TEST_KILAVUZU.md` — artık gerçek makinede sınandı
(Bölüm 75-78), üç kritik hata bulunup düzeltildi. Kalanlar orada,
öncelik sırasıyla.

**Önce şunları oku:** `GOVDE.md` (mimari + komutlar), sonra
`kararlar.md`'nin son 10 bölümü (en taze kararlar).

**Sonraki en mantıklı iş:** yukarıdaki üç ölçüm sorusundan birini
cevaplamak. Hepsi `agir_model_karsilastir.py` deseniyle ölçülebilir.

---

## 8. Yardımcı Betikler

| Betik | Ne yapar |
|---|---|
| `model_olcum.py` | Kurulu modelleri üç sınavdan geçirir (sohbet/karar/kod) |
| `agir_model_karsilastir.py` | Gerçek Node yazdırarak modelleri karşılaştırır |

İkisi de `/model olc` komutuyla gövdeye alınmış durumda ama ayrı ayrı
da çalıştırılabilir.

---

## 9. Komutlar (tam liste)

```
/proje <isim>          proje seç/aç          /projeler
/durum                 aktif proje/model     /yardim  /exit
/model                 kurulu modeller       /model hafif|agir <ad>
/model olc             tüm modelleri ölç, rol öner, güncelle
/arayuz                tarayıcı arayüzünü aç
/organ <ad> ac|kapa    organ aç/kapat        /tetik
/node                  kayıtlı Node'lar      /node yaz <istek>
/node yukle <ad|zip>   kur                   /node yukle <ad> guncelle
/node paketle <ad>     zip yap               /node kaldir <ad>
/node kurulu           kurulular + künyeler
/kod dizin <yol>       kod yazma kaynak dizini
/mcp                   MCP sunucuları
```
