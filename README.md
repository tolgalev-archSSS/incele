# Gövde — Minimal Gövde Tasarımı (kod hali)

> **Sistemi hiç bilmiyorsanız `GOVDE.md`'yi okuyun** — tek başına yeten,
> her şeyi (motor değişimi, organ ekleme, node ekleme dahil) anlatan
> tam tarif orada. Bu dosya günlük kullanım özetidir.

Bu proje, `minimal_govde_tasarimi.md` dokümanındaki tasarımın çalışan
koddaki karşılığıdır. Şu an tek işi şudur:

```
Kullanıcı mesaj gönderir -> Gövde -> [boş slot] -> Model (Ollama) -> Gövde -> Kullanıcı
```

Kod yazma, görsel üretme, ekran okuma gibi yetenekler **bilinçli olarak
yoktur**. Bunlar ileride Bölüm 5'teki "organ / node" ayrımına göre,
Bölüm 4'teki boş slot üzerinden eklenecektir.

## Klasör Yapısı

```
govde/
  main.py                  <- giriş noktası
  bootstrap.py             <- başlatma sırası (1-8)
  config.yaml              <- model adresi, adı, timeout'lar, akış modu
  requirements.txt
  core/
    logging_setup.py       <- 1. Loglama
    error_handling.py      <- 2. Hata Yönetimi
    config.py              <- 3. Konfigürasyon
    health_check.py        <- 4. Sağlık Kontrolü
    model_client.py        <- 5. Model İstemcisi (tek kapı)
    session_memory.py      <- 6. Oturum İçi Hafıza
    persistent_memory.py   <- 7. Kalıcı Hafıza (index.md, proje klasörleri)
    io_interface.py        <- 8. Giriş/Çıkış Arayüzü (yalnızca terminal)
    pipeline.py            <- Gövdenin akışı (Bölüm 1) + slot'un yeri
    slot.py                <- Bölüm 4: slot sözleşmesi (boş)
    girdi.py               <- girdi kapısı + sürekli dinleyen organlar
    ayarlar.py             <- ayarlar.yaml (programın yazdığı dosya)
    saglayicilar/          <- model motorları (ollama.py) — değiştirilebilir
  tests/
    test_govde.py          <- model çağrılmadan uçtan uca testler
  hafiza/
    index.md
    donanim_profili.md
    <proje_adi>/
      guncel_durum.md
      arsiv/
```

`pipeline.py` gövdenin kendisidir; `io_interface.py` yalnızca terminaldir.
İleride terminal yerine başka bir arayüz gelirse akış değişmez.

## Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Ollama'nın yerelde çalışıyor ve `config.yaml`'da belirtilen modelin
indirilmiş olması gerekir:

```bash
ollama pull llama3
ollama serve   # genelde otomatik çalışır
```

Python 3.10+ gerekir.

## Çalıştırma

```bash
python3 main.py
```

Testler (Ollama gerekmez, model çağrılmaz):

```bash
python3 -m unittest discover -s tests -v
```

## Kullanım

- Açılışta `hafiza/index.md` okunur, kayıtlı projeler listelenir ve
  **en son güncellenen** proje "geçen sefer burada kalmıştık" diye
  hatırlatılır.
- `hafiza/donanim_profili.md` doluysa (şablon yorumlarından fazlası
  varsa) modelin bağlamına otomatik eklenir.
- `/proje <isim>` ile bir projeye geçilir ya da yeni proje açılır. Proje
  varsa `guncel_durum.md` içeriği de modelin bağlamına eklenir — yani
  sadece siz değil, model de kaldığı yerden devam eder. Var olan bir
  projenin adını komutsuz yazmak da aynı şekilde çalışır.
- **Ctrl+C**: cevap beklenirken basılırsa yalnızca o istek iptal edilir,
  program kapanmaz. Girdi beklerken basılırsa program kapanır.
- Çıkışta oturum kaydedilir. Aktif proje seçilmemişse hangi projeye
  kaydedileceği **sorulur**; `/atla` ile kaydetmeden çıkılabilir.
  Soru sorulamıyorsa (boru hattı, EOF) tarihli bir klasöre yazılır —
  alakasız oturumların ortak bir çöp klasöründe birikmemesi için.

## Ayarlar

`config.yaml` düzenlenebilir ya da ortam değişkenleriyle geçici olarak
override edilebilir:

| Ortam değişkeni | Karşılığı |
|---|---|
| `OLLAMA_HOST` | `model.host` |
| `OLLAMA_MODEL` | `model.model_name` |
| `OLLAMA_TIMEOUT` | `model.timeout` (üretim) |
| `OLLAMA_HEALTH_TIMEOUT` | `model.health_timeout` |
| `OLLAMA_STREAM` | `model.stream` |
| `GOVDE_MEMORY_DIR` | `memory.dir` |

`memory.dir` göreli verilirse **gövdenin kendi klasörüne** göre çözülür,
programın çalıştırıldığı dizine göre değil.

## Model Seçimi

İki rol vardır: `hafif` (sohbet ve karar üretimi) ve `agir` (derin işler,
Dispatcher'ı bekliyor). Bir kere seçilir, kalıcıdır.

```yaml
model:
  hafif: "llama3"
  agir: null
```

`/model hafif <ad>` ile değiştirilir; seçim `ayarlar.yaml`'a yazılır ve
sonraki açılışlarda da geçerlidir. Kurulu model listesi config'den değil
motordan çekilir — indirdiğiniz yeni bir model hiçbir şey yazmadan
`/model` çıktısında görünür.

**İki ayar dosyası, iki sahip:** `config.yaml`'ı insan yazar (varsayılanlar,
açıklamalar); `ayarlar.yaml`'ı program yazar (sizin seçiminiz). İkincisi
birincisini ezer.

## Motoru Değiştirmek

Ollama'ya özgü her şey `core/saglayicilar/ollama.py` içindedir. Başka bir
motora geçmek için: bu klasöre yeni bir dosya, `KAYIT` sözlüğüne bir satır,
`config.yaml` -> `model.saglayici`. Gövdenin geri kalanına dokunulmaz.

## Organlar

Sürekli dinleyen organlar (mikrofon gibi) slot'a değil **girdi kapısına**
bağlanır, çünkü ortada bir istek yokken sinyal üretirler. Varsayılan
kapalıdır:

```
/organ                 listele
/organ mikrofon ac     aç (kalıcı)
```

Mikrofon organının kendisi henüz kurulmadı; ayar açılabilir, organ
eklendiği gün devreye girer. Hiçbir organ açık değilken girdi kapısı
tamamen devre dışıdır — fazladan thread açılmaz.

## Genişleme Noktası (Slot)

`core/slot.py` slot'a takılacak şeyin sözleşmesini tanımlar; `core/pipeline.py`
içindeki `Pipeline.register_slot_handler()` ise takma noktasıdır. Slot bir
zincirdir — birden fazla parça takılabilir. Şu an boş.

```python
class SlotHandler:
    def before_model(self, ctx) -> str | None: ...   # None -> modele devam
    def after_model(self, ctx, reply) -> str: ...    # cevabı görür
```

- **Organ** (algılar ve aktarır): `ctx.extra_context`'e yazar, `None` döner.
- **Node** (bir işi yapıp bitirir): sonucunu döner, model hiç çağrılmaz.

`before_model` kayıt sırasıyla, `after_model` ters sırayla çalışır.

Dikkat: slot istek yolundadır, yalnızca kullanıcı mesaj gönderdiğinde
çalışır. Sürekli dinleyen bir organ (mikrofon gibi) buraya değil
gövdenin girdi kapısına bağlanır — ayrıntısı `kararlar.md` Bölüm 17.3.

Bu ayrım `tests/test_govde.py` içinde iki örnekle gösterilmiştir.

## Kapsam Dışı (bu aşamada, dokümanla birebir aynı)

- Kod yazma, test etme, sürüm oluşturma
- Görsel oluşturma/okuma, ekran görme, ses duyma
- Birden fazla persona/karakter yönetimi
- Orkestratör, planlayıcı, Dispatcher, Node ağırlık sistemi
- Otomatik proje eşleştirme (NLP vb.), arşiv arama/özetleme
- Oturum özetinin modele özetletilmesi (hâlâ ham döküm)

## Bağlam Penceresi

Modele giden mesaj listesi sınırsız büyümez; `config.yaml` içindeki
`memory.max_turns` ve `memory.max_chars` pencereyi sınırlar. Önemli
ayrım: **modelin gördüğü pencere sınırlıdır, kayıt tamdır.** Kapanışta
`guncel_durum.md`'ye yazılan özet her zaman konuşmanın tamamıdır,
pencereden düşmüş mesajlar dahil.

Önceki oturum özeti bağlama eklenirken `memory.max_summary_chars` ile
sınırlanır; aşılırsa özetin en yeni kısmı alınır (dosya kırpılmaz).

`/durum` komutu pencerenin ne kadar dolduğunu gösterir.

Sistem prompt'u, donanım profili ve önceki oturum özeti **tek bir
`system` mesajında** birleştirilerek gönderilir — bazı sohbet
şablonları birden fazla system mesajını tuhaf işler.

## Komutlar

| Komut | İşi |
|---|---|
| `/proje <isim>` | projeye geç ya da yeni proje aç |
| `/projeler` | kayıtlı projeleri listele |
| `/durum` | aktif proje, aktif model, bağlam penceresi |
| `/model` | kurulu modelleri ve seçili rolleri göster |
| `/model hafif <ad>` | sohbet modelini kalıcı seç |
| `/model agir <ad>` | ağır işler modelini kalıcı seç |
| `/organ` | girdi organlarını listele |
| `/organ <ad> ac\|kapa` | organı aç/kapat (kalıcı) |
| `/yardim` | komut listesi |
| `/exit` | kaydederek çık |

Cevap gelirken **Ctrl+C** yalnızca o isteği iptal eder, program
kapanmaz. Girdi beklerken **Ctrl+C** kaydederek çıkar.

## Dayanıklılık Notları

- Kapanış yolu tektir: `/exit`, Ctrl+C ya da beklenmedik hata — hepsinde
  oturum kaydedilir.
- Akış sürerken Ctrl+C basılırsa ekrana çıkan yarım cevap geçmişte
  tutulur; kullanıcının gördüğü ile modelin gördüğü ayrışmaz.
- `guncel_durum.md` atomik yazılır (önce `.tmp`, sonra `os.replace`);
  yazma sırasında program ölse bile dosya yarım kalmaz.
- Log dosyası açılamazsa gövde yine de çalışır, yalnızca konsola loglar.

## Bilinen Sınırlar

- Aynı hafıza klasörüne iki gövde aynı anda yazarsa son yazan kazanır
  (tek kullanıcı için tasarlandı, kilitleme yok).
- `arsiv/` sınırsız birikir, temizlenmez.
- Oturum özeti ham döküptür, modele özetletilmez (Bölüm 8.5 kararı).
