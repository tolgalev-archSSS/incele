# Gövde — Tam Tarif

> Bu doküman kendi kendine yeter. Başka hiçbir dosyayı okumadan
> sistemin ne olduğu, nasıl çalıştığı ve nasıl genişletileceği buradan
> anlaşılır. Kod örnekleri gerçek imzalarla yazılmıştır, olduğu gibi
> çalışır.

---

## 1. Bu Nedir

Gövde, yerel bir dil modeline (bugün Ollama üzerinde çalışan `llama3`)
bağlanan, terminalde çalışan, Python ile yazılmış bir sohbet
programıdır. Ama asıl amacı sohbet etmek değildir.

Asıl amacı şudur: **ileride üzerine yetenek eklenebilecek, sağlam ve boş
bir iskelet olmak.** "Yetenek" derken kastedilen şey, ekranı görmek,
mikrofonu dinlemek, kod yazmak, bir dosyayı işlemek gibi işlerdir.
Bunların hiçbiri bugün yoktur ve bu bir eksiklik değil, bilinçli bir
karardır.

Tasarımın temel ilkesi: **önce gövde tek başına kusursuz çalışsın, eklemeler
sonra gelsin.** Sağlam olmayan bir iskeletin üzerine organ takmak, sonradan
her şeyi sökmek demektir. Bu yüzden bugüne kadarki bütün emek, ekleme
yapmaya değil, iskeleti kararlı hale getirmeye harcanmıştır.

Bugün iskelet bitmiştir. Eklemelerin nereye ve nasıl bağlanacağı da
kararlaştırılmış ve kodda yeri açılmıştır — ama hiçbiri takılmamıştır.

---

## 2. Bugün Ne Yapıyor, Ne Yapmıyor

**Yapıyor:**

- Kullanıcıdan mesaj alır, yerel modele gönderir, cevabı akış halinde
  (harf harf) ekrana yazar.
- Konuşmayı projelere ayırarak diske kaydeder. Program kapanıp yeniden
  açıldığında kaldığı yerden devam eder — hem kullanıcı hem model için.
- Hangi modelin kullanılacağını kalıcı olarak ayarlatır.
- Ctrl+C, model çökmesi, elektrik kesintisi gibi durumlarda veri
  kaybetmez.

**Yapmıyor (bilinçli olarak):**

- Kod yazmıyor, test etmiyor, dosya işlemiyor.
- Görsel üretmiyor, ekranı görmüyor.
- Ses duymuyor (mikrofonun *kapısı* açık, organın kendisi yazılmadı —
  bkz. Bölüm 10).
- Birden fazla karakter/persona yönetmiyor.
- Üç Node'u var: `dosya_oku`, `metin_ozetle` ve `kod_yaz`. Kod yazma
  için ağır bir kodlama modeli seçilmesi gerekir (bkz. Bölüm 12b).
- Ekran görme, ses duyma gibi yetenekler henüz yazılmadı.

---

## 3. Kurulum ve Çalıştırma

Python 3.10 veya üzeri gerekir.

```bash
cd govde
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # yalnızca requests ve PyYAML
```

Ollama'nın kurulu ve çalışıyor olması gerekir:

```bash
ollama serve
ollama pull llama3
```

Çalıştırma:

```bash
python3 main.py
```

Model olmadan doğrulama (Ollama gerekmez, ~3 saniye sürer):

```bash
python3 -m unittest discover -s tests -v
```

Ollama ayakta değilse gövde açılmaz ve ne yapılması gerektiğini
söyleyen bir kontrol listesi basar. Bu kasıtlıdır: yarım çalışan bir
gövde, hiç çalışmayandan daha kötüdür.

---

## 4. Dosya Haritası

```
govde/
  main.py                    giriş noktası
  bootstrap.py               açılış sırasını yöneten dosya (Bölüm 5)
  config.yaml                İNSANIN yazdığı ayarlar (açıklamalı)
  ayarlar.yaml               PROGRAMIN yazdığı ayarlar (otomatik oluşur)
  requirements.txt

  core/
    logging_setup.py         loglama (govde.log, boyut sınırlı)
    error_handling.py        hata sınıfları ve yakalama çerçevesi
    config.py                ayarların okunması ve birleştirilmesi
    health_check.py          model erişilebilir mi kontrolü
    model_client.py          MODELE AÇILAN TEK KAPI
    saglayicilar/            motorlar — Ollama burada, değiştirilebilir
      __init__.py            motor sözleşmesi + kayıt defteri
      ollama.py              Ollama'ya özgü HER ŞEY
    session_memory.py        o anki konuşma (bağlam penceresi burada)
    persistent_memory.py     diske kayıt (proje klasörleri, arşiv)
    pipeline.py              GÖVDENİN AKIŞI + slot'un takıldığı yer
    slot.py                  slot sözleşmesi (Node ve "bakan" organlar)
    node.py                  NODE SÖZLEŞMESİ
    node_defteri.py          Node keşfi, denetimi, ön elemesi
    node_yurutucu.py         Node'ları ayrı süreçte, zaman aşımıyla çalıştırır
    node_uretim.py           /node yaz üretim hattı (çözümleme -> onay -> deneme)
    gunluk.py                oturum günlüğü (gunluk/ altına)
    yardimci.py              ortak: JSON ayıklama, Türkçe kök eşleştirme
    organlar/mikrofon.py     sürekli dinleyen girdi organı (isteğe bağlı)
    node_yazar.py            ağır model taslak yazar, onayı insan verir
    mcp/                     MCP köprüsü — hazır araçlar Node'a çevrilir
      istemci.py             JSON-RPC over stdio (bağımlılık eklemez)
      kopru.py               MCP aracı -> Node, yazma izni kapısı
    dispatcher.py            hangi Node, hangi sıra, hangi parametre
    tetikleyiciler.py        kullanıcının kendi komutları
    parametre.py             parametre türleri + menü listesi
    node_uretim.py           /node yaz üretim hattı (durum makinesi)
    node_deneme.py           kademeli deneme (ayrı süreç, zaman aşımlı)
    _deneme_kosucu.py        denemenin çalıştığı ayrı süreç
    yetenek.py               bağımlılık kontrolü
    olay_akisi.py            iç ses: çalışma sinyalleri arayüze
    arayuz/                  tarayıcı arayüzü — ikinci ön yüz
      sunucu.py              yerel HTTP sunucusu (jetonlu)
      sayfa.html             panelli sayfa
      nodeler.html           Node yönetim ekranı (ayrı pencere)
    kod_alani.py             YAZMA İZNİNİN SINIRI + git güvencesi
    kod_hizmeti.py           sınır + uygulayıcı + commit'i bir arada tutar
    kodlayicilar/            kod düzenleyiciler — değiştirilebilir
      ici.py                 kendi minimal halimiz, bağımlılık yok
      aider.py               aider'ı tek seferlik çağıran sarmalayıcı
    girdi.py                 girdi kapısı (sürekli dinleyen organlar)
    io_interface.py          terminal (yalnızca ekran ve klavye)
    ayarlar.py               ayarlar.yaml okuma/yazma

  tetikleyiciler.yaml        İNSANIN yazdığı komut kuralları
  NODE_YAZMA.md              Node yazma kuralları (tek nüsha)
  nodes/                     GELEN KUTUSU — yeni/atılan Node'lar
  nodes_kurulu/              KURULU Node'lar + künyeleri (.yaml)
  paketler/                  paylaşılabilir .zip paketler
  gunluk/                    oturum günlükleri (her açılışta yeni dosya)
    dosya_oku.py             referans Node
    metin_ozetle.py          referans Node
    kod_yaz.py               kod düzenleme Node'u (ağır)
    taslak/                  ONAY BEKLEYEN taslaklar — TARANMAZ
  tests/                     418 test, model çağırmadan çalışır
  hafiza/                    kalıcı hafıza (Bölüm 7)
```

İki dosya özellikle önemlidir:

- **`core/pipeline.py` gövdenin kendisidir.** Mesajın nereden geçtiği
  orada tanımlıdır.
- **`core/io_interface.py` yalnızca terminaldir.** Yarın terminal yerine
  bir arayüz gelirse akış değişmez, sadece bu dosya değişir.

---

## 5. Açılış Sırası

Program açılırken bileşenler belirli bir sırayla ayağa kalkar. Sıra
keyfî değildir: her adım kendinden öncekine ihtiyaç duyar.

```
main()
  ↓
bootstrap()
  ↓
1. Loglama          — ilk açılır, sonraki her hata kaydedilebilsin diye
2. Hata Yönetimi    — sonraki işlemler bu çerçevede çalışır
3. Konfigürasyon    — adres, model, timeout okunur
4. Sağlık Kontrolü  — modele erişim, kullanıcı yazmadan ÖNCE doğrulanır
5. Model İstemcisi  — bağlantı nesnesi kurulur
6. Oturum Hafızası  — boş konuşma geçmişi hazırlanır
6.5 Akış (Pipeline) — gövdenin akışı + boş slot
7. Kalıcı Hafıza    — index.md okunur, proje listesi hazırlanır
7.5 Girdi Kapısı    — açık organlar bağlanır (bugün hiçbiri açık değil)
8. Terminal         — ancak şimdi kullanıcıdan mesaj alınmaya başlanır
```

Loglama konfigürasyondan önce açılır (böylece konfigürasyon hatası da
loglanabilir); log dosyasının boyut ayarı konfigürasyon okunduktan sonra
mevcut yapıya uygulanır.

---

## 6. Bir Mesaj Nereden Geçer

```
Kullanıcı (ya da bir organ)
      │
      ▼
 Girdi Kapısı            ← sürekli dinleyen organlar buraya bağlanır
      │
      ▼
   Gövde (Pipeline)
      │
      ▼
 [ SLOT ZİNCİRİ ]        ← Node'lar ve "sorulunca bakan" organlar burada
      │                     bir Node işi bitirirse model HİÇ çağrılmaz
      ▼
 Model İstemcisi (tek kapı)
      │
      ▼
   Sağlayıcı (ollama.py) ← motora özgü her şey burada
      │
      ▼
   Model → cevap → Gövde → Kullanıcı
```

Bugün slot boştur, yani mesaj doğrudan modele gider. Girdi kapısında da
terminalden başka kimse yoktur, dolayısıyla kapı tamamen devre dışıdır
ve fazladan tek bir thread bile açılmaz.

---

## 7. Hafıza

Hafıza iki katmandır ve ikisi karıştırılmaz.

### 7.1 Oturum İçi Hafıza (program açıkken)

Konuşma listesi bellekte tutulur. Modele gönderilirken **tek bir sistem
mesajı** oluşturulur: sistem talimatı + donanım profili + önceki oturum
özeti birleştirilir. (Ayrı ayrı `system` mesajları göndermek bazı sohbet
şablonlarında sorun çıkarır.)

**Kritik ayrım: modelin gördüğü pencere sınırlıdır, kayıt tamdır.**

- Modele gönderilen liste `max_turns` ve `max_chars` ile kırpılır —
  yerel modellerin bağlam penceresi küçüktür, taşarsa model sessizce
  unutur.
- Diske yazılan özet ise **hiç kırpılmaz**. Pencereden düşmüş mesajlar
  bile eksiksiz kaydedilir.
- Pencere asla bir asistan cevabıyla başlamaz (sorusu görünmeyen bir
  cevap modeli yanıltır).

`/durum` komutu pencerenin ne kadar dolduğunu gösterir.

### 7.2 Kalıcı Hafıza (diskte)

```
hafiza/
  index.md                  hangi klasörde ne var — kısa liste
  donanim_profili.md        makine, işletim sistemi gibi sabit bilgiler

  hesap_makinesi/           bir proje = bir klasör
      guncel_durum.md       en son oturumun özeti (üzerine yazılır)
      arsiv/
          2026-07-15_ozet.md
          2026-07-20_ozet.md

  yazilim_x/
      guncel_durum.md
      arsiv/
```

**Kapanışta:** oturum özetlenir, aktif projenin `guncel_durum.md`'sine
yazılır, eski özet `arsiv/` altına taşınır. Aktif proje seçilmemişse
hangi projeye kaydedileceği **sorulur**. Soru sorulamıyorsa (boru hattı,
EOF) tarihli bir klasöre yazılır — alakasız oturumlar ortak bir çöp
klasöründe birikmesin diye.

**Açılışta:** `index.md` okunur, projeler listelenir, **en son
güncellenen** proje "geçen sefer burada kalmıştık" diye hatırlatılır.
`/proje <isim>` denince o projenin `guncel_durum.md`'si modelin
bağlamına eklenir — yani sadece kullanıcı değil, model de kaldığı yerden
devam eder.

`donanim_profili.md` doldurulmuşsa (şablon yorumlarından fazlası varsa)
her oturumda otomatik olarak modele verilir.

### 7.3 Dayanıklılık

- Yazma atomiktir: önce `.tmp` dosyasına yazılır, `fsync` edilir, sonra
  yerine konur. Yazma sırasında program ölse bile dosya yarım kalmaz.
- Kapanış yolu tektir: `/exit`, Ctrl+C ya da beklenmedik hata —
  hepsinde kayıt yapılır.
- Akış sürerken Ctrl+C basılırsa ekrana çıkmış yarım cevap geçmişte
  tutulur, sonra "yarım kaldı" diye işaretlenir. Kullanıcının gördüğü
  ile modelin gördüğü ayrışmaz.

---

## 8. Model Sistemi

### 8.1 İki Rol

```yaml
# config.yaml
model:
  hafif: "qwen2.5-coder:14b"   # sohbet, karar üretimi, çoğu Node
  agir:  "qwen3-coder:30b"     # Node yazımı gibi derin işler
```

İkisi de kullanılıyor. Seçim tahmin değil, ölçümle yapıldı
(`/model olc`, kararlar.md Bölüm 45-46) — buradaki isimler örnek,
`/model olc` kendi donanımına göre öneri verir. Dispatcher yazılalı
uzun oldu (Bölüm 17); `agir`, Node yazımı gibi çok adımlı/derin işlerde
devreye giriyor, `hafif` sohbet ve tek adımlık kararlarda.

### 8.2 İki Ayar Dosyası, İki Sahip

| Dosya | Kim yazar | Ne tutar |
|---|---|---|
| `config.yaml` | **insan** | varsayılanlar, açıklamalar, sistem ayarları |
| `ayarlar.yaml` | **program** | kullanıcının `/model` ve `/organ` seçimleri |

Öncelik: ortam değişkeni > `ayarlar.yaml` > `config.yaml` > varsayılan.

Program `config.yaml`'a asla yazmaz — yazsaydı içindeki bütün açıklama
satırları silinirdi. `ayarlar.yaml` bozulursa gövde yine açılır,
varsayılanlara düşer.

### 8.3 Model Değiştirme

```
/model                    kurulu modelleri ve seçili rolleri göster
/model hafif llama3       sohbet modelini seç (KALICI)
/model agir qwen-coder    ağır işler modelini seç (KALICI)
```

Kurulu model listesi `config.yaml`'dan değil **motorun kendisinden**
çekilir. Yani yeni bir model indirdiğinde hiçbir yere yazmadan listede
belirir. Seçim `ayarlar.yaml`'a yazılır, sonraki açılışlarda geçerlidir.

---

## 9. Ollama Nasıl Değiştirilir

Bu, tasarımın en baştan beri korumaya çalıştığı şeydir: *motor
değişebilir ama sözleşme sabit kalır.*

Gövdenin modele açılan tek kapısı `core/model_client.py`'dır ve bu dosya
Ollama'ya özgü **tek bir satır bile içermez**. Adresler, istek gövdesinin
biçimi, akış yanıtının çözümlenmesi, `llama3` ile `llama3:latest` etiket
farkı — hepsi yalnızca `core/saglayicilar/ollama.py` içindedir.

### 9.1 Sözleşme

Bir motorun gövdeye vermesi gereken söz dört maddedir:

```python
class Saglayici(Protocol):
    ad: str

    def saglik_kontrolu(self) -> None:
        """Erişilemiyorsa HealthCheckError fırlatır."""

    def modeller(self) -> List[str]:
        """Motorda gerçekten kurulu model adları."""

    def sohbet(self, messages: List[dict], model: str,
               stream: bool = False, on_token=None) -> str:
        """Sohbet Modu: geçmişi taşır, serbest metin döner."""

    def karar(self, prompt: str, model: str) -> str:
        """Karar Modu: geçmişsiz, JSON isteyen, kullanıcıya gösterilmeyen."""
```

### 9.2 Yeni Motor Ekleme — Üç Adım

**1.** `core/saglayicilar/yeni_motor.py` dosyasını yaz:

```python
class YeniMotorSaglayici:
    ad = "yeni_motor"

    def __init__(self, config):
        self.config = config

    def saglik_kontrolu(self) -> None:
        ...   # erişilemiyorsa HealthCheckError fırlat

    def modeller(self) -> list:
        ...   # kurulu model adlarını döndür

    def sohbet(self, messages, model, stream=False, on_token=None) -> str:
        ...   # akış varsa her parça için on_token(parca) çağır
        ...   # her hâlükârda TAM metni döndür

    def karar(self, prompt, model) -> str:
        ...   # tek mesaj, geçmiş yok, JSON döndür
```

**2.** `core/saglayicilar/__init__.py` içindeki `KAYIT` sözlüğüne ekle:

```python
KAYIT = {
    "ollama": OllamaSaglayici,
    "yeni_motor": YeniMotorSaglayici,      # ← tek satır
}
```

**3.** `config.yaml`'da seç:

```yaml
model:
  saglayici: "yeni_motor"
```

**Bitti.** `Pipeline`, `IOInterface`, hafıza, slot, komutlar — hiçbirine
dokunulmaz. Bunun gerçekten böyle olduğu testte doğrulanmıştır: sahte
bir motorla `ModelClient` sorunsuz çalışır.

---

## 10. Organlar — Nereye, Nasıl Bağlanır

**Organ tanımı:** dışarıdan bir sinyal alıp gövdeye ileten parça. Kendi
başına bir iş bitirmez, karar vermez — sadece algılar ve aktarır.

Kritik olan şudur: **iki tür organ vardır ve ikisi farklı yere
bağlanır.** Bu ayrım yapılmazsa sistem kasar.

| | Sorulunca bakan organ | Sürekli dinleyen organ |
|---|---|---|
| Örnek | "ekranda ne var?" | mikrofon |
| Ne zaman çalışır | kullanıcı mesaj gönderince | kendiliğinden, her an |
| Nereye bağlanır | **slot** (`pipeline.py`) | **girdi kapısı** (`girdi.py`) |
| Ne yapar | bağlama bilgi ekler | bir turu kendisi başlatır |

Sebebi: slot **istek yolundadır**, yani ancak kullanıcı bir şey yazınca
çalışır. Mikrofon ise kimse yazmadan da sinyal üretir. Sürekli çalışan
bir işi istek yoluna koyarsan, kullanıcı mesaj yazarken organı beklemek
zorunda kalır — kasma buradan gelir, organ sayısından değil.

### 10.1 Sorulunca Bakan Organ (slot'a takılır)

```python
from core.slot import SlotHandler, SlotContext

class EkranOrgani(SlotHandler):
    name = "ekran"

    def before_model(self, ctx: SlotContext):
        goruntu = ekrani_oku()                      # kendi işin
        ctx.extra_context.append(f"[Ekran] {goruntu}")
        return None          # ← None demek "akış modele devam etsin"
```

Bağlama:

```python
pipeline.register_slot_handler(EkranOrgani())
```

`ctx.extra_context`'e yazılanlar modelin sistem bağlamına eklenir.
Organ karar vermez, sadece bilgi taşır — bu yüzden `None` döner.

### 10.2 Sürekli Dinleyen Organ (girdi kapısına bağlanır)

```python
from core.girdi import GirdiOrgani

class MikrofonOrgani(GirdiOrgani):
    ad = "mikrofon"

    def baslat(self, gonder):
        # BLOKLAMA! Kendi thread'ini aç.
        def dinle():
            while self.calisiyor:
                metin = sesi_cozumle()      # kendi işin
                if metin:
                    gonder(metin)           # ← gövdeye mesaj bırakır
        threading.Thread(target=dinle, daemon=True).start()

    def durdur(self):
        self.calisiyor = False
```

Sonra `core/girdi.py` içindeki kayıt defterine ekle:

```python
KAYIT = {
    "mikrofon": MikrofonOrgani,     # ← None yerine sınıfı koy
}
```

Ve aç:

```
/organ mikrofon ac
```

**Bitti.** Gövdenin başka hiçbir yerine dokunulmaz.

### 10.3 Mikrofonun Bugünkü Durumu

Mikrofon organı **yazıldı ve kuruldu** (Bölüm 43, `core/organlar/mikrofon.py`).

- Girdi kapısı (`core/girdi.py`) inşa edilmiş ve test edilmiştir.
- Ayar mevcuttur, varsayılan **kapalıdır**: `organlar: {mikrofon: false}`
- `/organ mikrofon ac` çalışır, seçim kalıcıdır.
- Ses yakalama (`sounddevice`, `numpy`) ve çözümleme (`faster-whisper`)
  gövdenin çekirdek bağımlılıklarına eklenmedi — içe aktarma çalışma
  anına bırakıldı. Kurulu değilse gövde yine açılır, organ başlamaz;
  `/organ` komutu ne eksik olduğunu söyler: *"mikrofon: kapalı
  (PortAudio library not found)"* gibi.
- Konuşma bitişi sessizlikle (1 sn) anlaşılır; 0.6 sn altı sesler
  (öksürük, kapı sesi) yok sayılır; tek seferde 30 saniyeyi geçen
  dinleme kesilir.

Sözleşme değişmedi: `core.girdi.GirdiOrgani`'yi uygular, kendi
thread'inde çalışır, girdi kapısına bağlanır. `arecord` + `whisper.cpp`
gibi başka bir yol tercih eden biri aynı sözleşmeyi uygulayan başka bir
organ yazıp `mikrofon`'un yerini alabilir — bu dosya tek olası
uygulama, sözleşmenin kendisi değil. Organ yazımı için `ORGAN_YAZMA.md`'ye
bak.

**Güvenlik ağı:** hiçbir organ açık değilken girdi kapısı tamamen devre
dışıdır — okuma doğrudan terminalden yapılır, fazladan thread açılmaz,
yani bugünkü davranış birebir korunur. Bir organ başlatılırken patlarsa
gövde düşmez; hata loglanır, diğer organlar ve terminal çalışmaya devam
eder.

---

## 11. Node'lar — Nereye, Nasıl Bağlanır

**Node tanımı:** belirli bir işi yapan küçük ve bağımsız kod parçası.
Bir görevi başlatır ve bitirir. Girdi alır, iş yapar, çıktı üretir.

| | Organ | Node |
|---|---|---|
| Rolü | algılamak, iletmek | bir işi yapıp bitirmek |
| Karar verir mi | hayır, sadece taşır | kendi görevi içinde evet |
| Örnek soru | "ne oluyor?" | "şunu yap" |

Her ekleme öncesi sorulacak soru: *"bu bir algılama mı, yoksa bir görev
mi?"* Cevap netse doğru yere eklenir; net değilse henüz eklenmemelidir.

### 11.1 Node Nerede Yaşar

`nodes/` klasöründe, **dosya başına bir Node**. Açılışta klasör
otomatik taranır, `Node` alt sınıfları bulunur, denetlenir ve
kaydedilir. `/node` komutu kayıtlıları ve **reddedilenleri sebebiyle**
listeler.

Kod ve tanım aynı dosyadadır. `tetik_ifadesi` ayrı bir yaml'da dursaydı,
kod değişince tanım güncellenmez ve ikisi zamanla birbirinden koparadı.

### 11.2 Node Sözleşmesi

```python
# nodes/dosya_ozetle.py
from core.node import Node, NodeGirdi, NodeBaglam

class DosyaOzetle(Node):
    ad = "dosya_ozetle"
    tetik_ifadesi = "Bir dosyanın içeriğini özetlemek gerektiğinde."
    aciklama = "Verilen yoldaki metin dosyasını okur ve modele özetletir."
    agirlik = "hafif"
    gerekce = "tek dosya okuma, tek model çağrısı, dallanma yok"
    parametreler = {"dosya_yolu": "özetlenecek dosyanın yolu"}

    def calistir(self, girdi: NodeGirdi, baglam: NodeBaglam) -> str:
        yol = girdi.parametre("dosya_yolu")
        with open(yol, encoding="utf-8") as f:
            return baglam.modele_sor("Şunu özetle:\n" + f.read())
```

Dosyayı `nodes/` altına koymak yeterlidir. Başka hiçbir yere kayıt
satırı eklenmez.

**Alanlar:**

| Alan | Ne işe yarar |
|---|---|
| `ad` | benzersiz kimlik |
| `tetik_ifadesi` | kısa, tek cümle — **Dispatcher'ın prompt'una giren kısım budur** |
| `aciklama` | uzun, insan için — dokümantasyon ve log |
| `agirlik` | `hafif` ya da `agir` |
| `gerekce` | ağırlığın **somut** gerekçesi (zorunlu) |
| `parametreler` | Dispatcher'ın dolduracağı alanlar: ad → ne olduğu |

### 11.3 Girdi Nasıl Gelir

Node'a iki şey gelir:

- `girdi.metin` — kullanıcının isteği ya da zincirdeki bir önceki
  Node'un çıktısı.
- `girdi.parametreler` — Dispatcher'ın Karar Modu JSON'unda doldurduğu
  alanlar.

Node ne beklediğini `parametreler` alanında ilan eder, Dispatcher onu
doldurur. Bu sayede her Node'un içinde küçük bir metin ayrıştırıcı
olmasına gerek kalmaz. Eksik parametre `NodeHatasi` fırlatır.

### 11.4 Ağırlık Bir Temenni Değil, Uygulanan Kural

Node kendi modelini **seçemez**. `baglam.modele_sor()` her zaman Node'un
kendi ağırlığındaki modeli kullanır. `NodeBaglam` içinde model seçme
yolu yoktur — yani `hafif` işaretli bir Node, isteseydi bile ağır modeli
çağıramaz.

**Gerekçe zorunluluğu iki sertlikte denetlenir:**

| Durum | Sonuç | Neden |
|---|---|---|
| Gerekçe yok ya da bir iki kelime | **Kaydedilmez** | Nesnel kontrol, yanlış pozitifi yok. Göz ardı edilebilen bir uyarı çapa değildir. |
| Gerekçe var ama soyut ("güvenli olsun") | Kaydedilir, **uyarılır** | Sezgisel kontrol yanılabilir; Node'u sessizce düşürmemeli. |

Sebep ağırlık enflasyonudur: gerekçe istenmezse herkes her şeyi ihtiyaten
ağır işaretler ve ağırlık sistemi anlamını yitirir.

Geçerli gerekçe örneği: *"çok adımlı refactoring, birden fazla dosyaya
yazma"*. Geçersiz: *"güvenli olsun"*, *"emin olmak için"*.

### 11.5 Bozuk Node Gövdeyi Düşürmez

Bir Node dosyası import edilemezse, denetimden geçemezse ya da adı
çakışırsa: reddedilir, sebebi kaydedilir, gövde normal çalışmaya devam
eder. "Node'um neden çalışmıyor" sorusunun cevabı `/node` çıktısında
görünür:

```
Kayıtlı Node'lar:
  satir_say [hafif]
      Bir dosyanın kaç satır olduğunu öğrenmek gerektiğinde.
      parametreler: dosya_yolu

Reddedilenler:
  her_sey (her_sey.py): gerekçe fazla kısa: 'güvenli olsun'
```

### 11.6 Node'lar Birbirini Tanımaz

Bu değişmez bir kuraldır. Bir Node dosyası başka bir Node'u import
etmez. Zincirleme yalnızca Dispatcher üzerinden olur:

```
Node A ──► çıktı ──► Dispatcher ──► girdi ──► Node B
```

A, B'nin var olduğunu bilmez. "A'dan sonra B çalışsın mı" kararını
yalnızca Dispatcher verir. Bunun güzel bir yan etkisi var: her Node tek
başına test edilebilir.

### 11.7 Ön Eleme Zaten Kurulu

Node defteri iki aşamalı seçimin **birinci aşamasını** sahiplenir:
`defter.adaylar(istek, k=5)` ucuz bir kelime örtüşmesiyle en olası K
Node'u daraltır. Model çağrılmaz.

Dispatcher yöntemin ne olduğunu bilmez — bugün kelime örtüşmesi, yarın
embedding benzerliği. Yöntem güçlenir, mimari değişmez. Hiçbir aday
tutmasa bile boş liste dönmez; nihai seçimi zaten model yapacaktır.

### 11.8 Hazır Node'lar: MCP

Her Node'u elden yazmak gerekmez. **Model Context Protocol (MCP)**, dış
araç çağırmanın fiilî açık standardı haline geldi ve yüzlerce hazır
sunucu var: dosya sistemi, git/GitHub, Postgres, Slack, Sentry,
tarayıcı (Puppeteer), Brave Search, Notion, Kubernetes. Hiçbiri için
bulut modeli ya da Claude Desktop gerekmiyor.

Senin Node sözleşmesi bir MCP araç şemasının neredeyse aynısı olduğu
için köprü otomatik:

| Node | MCP |
|---|---|
| `ad` | `name` |
| `aciklama` | `description` |
| `parametreler` | `inputSchema.properties` |

```yaml
# config.yaml
mcp:
  sunucular:
    dosya:
      acik: true
      komut: ["npx", "-y", "@modelcontextprotocol/server-filesystem", "/home/ben/projeler"]
      agirlik: hafif
```

Açılışta sunucu başlatılır, araçları Node olarak kaydedilir ve `/node`
listesinde `[MCP: dosya]` etiketiyle görünür. Bir sunucunun patlaması
gövdeyi düşürmez — hata `/mcp` çıktısında görünür.

**MCP istemcisi bağımlılık eklemez.** Protokol JSON-RPC 2.0 ve yerel
sunucular stdio kullanıyor, dolayısıyla `subprocess` + `json` yeterli.
Gövdenin iki paketlik bağımlılık listesi bozulmadı.

**MCP'nin getirmediği iki şey ve nasıl dolduruldu:**

- `agirlik` MCP'de yok → sunucu bazında config'den gelir.
- `gerekce` MCP'de yok → otomatik olarak "MCP sunucusundan geldi:
  `<sunucu>/<arac>`" yazılır. Bu somut bir ifadedir (nereden geldiğini
  söyler), ama `/node` listesinde ithal Node'lar ayrı işaretlenir: elle
  yazılmış Node ile ithal Node aynı şey değildir.
- `tetik_ifadesi` MCP'de yok (yalnızca uzun `description` var) →
  açıklamanın ilk cümlesinden türetilir.

### 11.9 MCP Yazma Araçları Kilitli Gelir

**Kritik:** MCP sunucuları gövdenin `kod_alani` sınırını **tanımaz**.
Kendi yetkileriyle çalışırlar. Bir MCP dosya sistemi sunucusu bizim izin
sınırımıza bakmaz.

Bu yüzden:

- Her sunucu varsayılan **kapalı** (`acik: false`).
- Yazma/silme yetkili araçlar kayıtlıdır ama **kilitlidir**; çağrılırsa
  net bir hata verir ve izin ister.
- `/mcp izin <arac>` ile açılır, seçim `ayarlar.yaml`'a yazılır.

Okuma/yazma sınıflandırması sezgiseldir: araç adı hem İngilizce hem
Türkçe köklere göre eşleştirilir, şemada `readOnlyHint`/`destructiveHint`
varsa ona güvenilir. **Emin olunamayan araç yazma sayılır** — yanılma
yönü kasıtlı olarak güvenli tarafa doğrudur. Fazladan izin sormak,
sessizce silmekten iyidir.

Alan tavsiyesi de aynı yöne işaret ediyor: yazma araçlarını asla
otomatik onaylamamak, dosya sistemi erişimini tek bir dizine kısıtlamak,
veritabanı sunucusunu salt okunur tutmak.

### 11.10 Ollama'nın Kendi Araç Çağırması — Kullanılmıyor

Araç destekli bir modele araçları verip kendisinin seçmesini
sağlayabilirdik. **Kasıtlı olarak yapılmıyor**, çünkü o zaman karar
modelin sohbet döngüsünün içine girer — Bölüm 11.2'nin açıkça
yasakladığı şey: Sohbet Modu ile Karar Modu'nun aynı çağrıda
birleşmesi. Dispatcher'ın var olma sebebi kararı sohbetten ayırmak.

Kalite tarafı da bunu destekliyor: yerel modeller karmaşık çok adımlı
araç çağırmada bulut modellerinin gerisinde; basit akışlar (tek araç,
net parametreler) iyi çalışıyor. İki aşamalı seçim ve 5 adım sınırı tam
olarak bunu hesaplayan tasarım.

### 11.11 Node Yazımı Ağır Modelle Yapılır

Bu bir çalışma zamanı kuralı değil, süreç kuralıdır: bir Node'un
*kendisini yazmak* her zaman ağır modelle yapılır. Sebep Node'un çalışma
ağırlığı değil — bir Node tasarlamak bir mimari karardır ve derin
düşünme gerektirir.

**Gövde kendi Node'unu yazabilir, ama onay ister:**

```
/node yaz "bir dosyanın satır sayısını döndür"    -> nodes/taslak/ altına yazar
/node taslak                                      -> denetim sonucunu gösterir
/node onayla satir_say                            -> nodes/ altına taşır
```

`nodes/taslak/` klasörü **taranmaz**. Neden: üretilen Node dosyası
`nodes/` altına düşerse açılışta import edilir ve tam Python yetkisiyle
çalışır. Sandbox yok. Doğrudan yazma izni vermek, gövdenin kendisine
sınırsız yetki verebilmesi demektir. Ağır model taslağı yazar, onayı
insan verir.

**İnce nokta:** bir taslağı import ederek doğrulamak bile kodu
çalıştırmak demektir — yani onay kapısını baypas eder. Bu yüzden taslak
denetimi tamamen **statiktir**: AST okunur, hiçbir şey çalıştırılmaz.
Denetim `ad`, `tetik_ifadesi`, `agirlik`, `gerekce` ve `calistir`
varlığını kontrol eder; ayrıca dikkat çekilecek çağrıları listeler
(`subprocess`, `eval`, dosya silme, ağ erişimi). Bunlar engel değil —
insan neye bakacağını bilsin diyedir.

Denetimden geçmeyen taslak onaylanamaz.

Ağırlık ataması Node'a göre değişir, kategoriye göre değil. "Kod yazan
her Node ağırdır" gibi toptan bir kural yanlıştır: basit bir
find-replace Node'u ile çok dosyalı bir refactoring Node'u aynı
kategoride olsalar bile farklı ağırlıkta olabilir. Ağırlık, kayıt
anında bir kez belirlenir; her istekte yeniden sorgulanmaz.

## 12. Dispatcher

Dispatcher, bir isteğin hangi Node'lara ve hangi modele gideceğine karar
veren parçadır. Slot'a takılır — gövdenin akışı değişmez. Kapatılabilir
(`config.yaml -> dispatcher.acik: false`); kapalıyken gövde saf sohbet
olarak çalışır.

Dispatcher bir yapay zekâ **değildir**. Kendi kimliği, kişiliği, sohbet
rolü yoktur. Kararlarını üretmek için hafif modeli yalnızca bir araç
olarak çağırır.

### 12.1 Üç Yol

```
mesaj
  │
  ├─ 1. Kullanıcı tetikleyicisi eşleşti mi?  (tetikleyiciler.yaml)
  │        evet → o Node doğrudan çalışır. MODEL HİÇ ÇAĞRILMAZ.
  │
  ├─ 2. Cümlede bir eylem fiili var mı?  ("oluştur", "oku", "özetle"...)
  │        evet → Karar Modu ile Node seçimi
  │
  └─ 3. Hiçbiri → mesaj normal sohbet olarak akar.
```

Üçüncü yolun varlığı kritiktir: "nasılsın" gibi her mesaj için karar
modeli çağrılsaydı, sohbet iki model çağrısına çıkar ve gövde belirgin
şekilde yavaşlardı.

### 12.2 Tetikleyiciler — Kendi Komutunuzu Yazmak

`tetikleyiciler.yaml` insan tarafından yazılır. Tek cümlelik kurallar:

```yaml
- de: "dosyayı oku"
  calistir: dosya_oku
  parametreler:
    dosya_yolu: "{kalan}"
```

`"dosyayı oku /tmp/notlar.txt"` yazdığınızda `dosya_oku` Node'u çalışır
ve `dosya_yolu` parametresi `/tmp/notlar.txt` olur. `{kalan}` cümlenin
tetikleyiciden sonraki kısmıdır.

Ayrıntılar:

- Eşleşme cümlenin **başında** aranır. "acaba dosyayı oku mu demeliyim"
  yanlışlıkla tetiklenmez.
- Büyük/küçük harf ve Türkçe karakter farkı önemsizdir: "dosyayi oku"
  da tutar.
- Uzun ifadeler önce denenir: "derin ara" ile "ara" çakışmaz.
- `{kalan}` **orijinal** metinden alınır, sadeleştirilmiş halinden
  değil — yoksa dosya yollarındaki noktalar bozulurdu.
- `/tetik` komutu tanımlı kuralları listeler.
- Bozuk bir tetikleyici dosyası gövdeyi düşürmez.

### 12.3 Karar Yolu

Tetikleyici tutmadıysa ve cümlede bir eylem fiili varsa:

1. **Ön eleme** (ucuz, model yok): `defter.adaylar()` en olası K Node'u
   `tetik_ifadesi`'ler üzerinden daraltır.
2. **Karar Modu**: yalnızca bu K aday modele sunulur; hangi Node'lar,
   hangi sırayla, hangi parametrelerle — JSON olarak istenir.
3. **Doğrulama**: modelin çıktısına güvenilmez. Var olmayan Node adı,
   bozuk JSON, sınırı aşan zincir → plan reddedilir.
4. Plan bozuksa **bir kez daha** sorulur; yine bozuksa sessizce sohbete
   düşülür.

Eylem fiili sezgiseli kökten sonra yalnızca bilinen çekim eklerini
kabul eder, böylece "yapay zeka" cümlesi "yap" fiili sanılmaz.
Fiil listesi `config.yaml`'dadır.

### 12.4 Zincir

- Node'ları sırayla çalıştırır; A'nın çıktısı B'nin girdisi olur.
- En fazla `azami_adim` adım (varsayılan 5).
- Her Node'a **kendi ağırlığındaki** model verilir.
- Hata olursa zincir durur, o ana kadar tamamlananlar şeffaf gösterilir,
  hangi adımda patladığı söylenir, "tamamlandı" denmez:

```
[1] dosya_oku
birinci satir
ikinci satir

DURDU: 'metin_ozetle' adımında hata: Özetlenecek metin yok.
```

- Tek adımlık işlerde gürültü yapılmaz, yalnızca sonuç verilir.

### 12.5 Yeniden Planlama

Bir Node, çıktısının planı geçersiz kıldığını anlarsa `YenidenPlanla`
fırlatır:

```python
raise YenidenPlanla("bu aslında kod yazma işiymiş", "kod yaz ...")
```

Dispatcher yeniden planlar. Bu bir **istisnadır**, hedeflenen davranış
değildir. Yeniden planlama adım bütçesinden düşülür — böylece sürekli
yeniden planlayarak adım sınırı dolanılamaz.

### 12.6 Kodun Doğrulayamadığı Kısım

Şimdiye kadar her şey sahte modelle test edilebildi, çünkü hepsi kod
doğruluğu meselesiydi. Dispatcher farklıdır: **kalitesi modelin
davranışına bağlıdır.** Testler boruların doğru bağlandığını doğrular
(418 test) ama modelin *doğru Node'u seçtiğini* doğrulayamaz. Karar
prompt'u gerçek model karşısında ayarlanacak bir şeydir.

Tetikleyici yolu tam olarak bu yüzden vardır: kritik ve sık kullanılan
işler model kararına hiç bırakılmaz.

## 12b. Kod Yazma

Kod yazma tek bir Node'dur (`nodes/kod_yaz.py`) ve **ağır** işaretlidir.
Gerekçesi somut: birden fazla dosyaya yazma, çok adımlı düzenleme, git
commit'i. Bu, kod yazan her Node'un ağır olması gerektiği anlamına
gelmez — bu Node özelinde ağırdır.

### 12b.1 Önce Model

Sohbet modeli (llama3 gibi) kod düzenlemede yetersiz kalır. Bir modelin
sohbette kod sorusu cevaplaması ile bir kodlama ajanını sürüklemesi —
repoyu okuyup, değişiklik planlayıp, dosyaları düzenlemesi — farklı
işlerdir.

```
/model agir qwen3-coder-next     (ya da qwen2.5-coder)
```

Ağır model seçilmemişse gövde kod yazmayı denemez, ne gerektiğini söyler.

### 12b.2 Bağlam Kırpma Tuzağı

Ollama, modelin bağlamını varsayılan olarak küçük tutar ve aşan kısmı
**sessizce** kırpar. Kod düzenlerken bu ölümcüldür: dosyanın yarısını
görmeyen model yarısını siler. Bu yüzden `config.yaml -> model.num_ctx`
açıkça gönderilir (varsayılan 16384). `0` verirseniz motor varsayılanına
dönülür — kod yazarken önerilmez.

### 12b.3 İki Kip — Varsayılan Orijinale Dokunmaz

**`cikti` kipi (varsayılan).** Kaynak dosyalar yalnızca okunur. Sonuç,
çıktı dizininde zaman damgalı bir klasöre yazılır:

```
/govde_cikti/2026-07-30_082108/hesap.py
```

Orijinal hiç değişmediği için geri alacak bir şey yoktur — **git
gerekmez.** Her iş kendi klasöründe durur, yani doğal bir geçmiş oluşur
ve iki iş birbirini ezmez. Sonucu görüp beğenirsen kendin kopyalarsın.

**`yerinde` kipi.** Dosyalar bulundukları yerde değiştirilir. Bu kipte
git zorunludur: dizin bir git deposu olmalı ve çalışma alanı temiz
olmalıdır; iş sonunda commit atılır ve geri alma `git revert <hash>`
ile yapılır.

```
/kod                             durumu göster
/kod dizin ~/projeler/x          kaynak dizin
/kod cikti ~/govde_cikti         çıktı dizini
/kod kip cikti                   (ya da: /kod kip yerinde)
```

Her iki kipte de ortak kurallar:

- Okuma kaynak dizinin dışına çıkamaz; `..`, mutlak yol ve sembolik bağ
  ile kaçış reddedilir.
- Yazma, izinli kökün dışına çıkamaz.
- Çıktı dizini kaynak dizinin **içinde olamaz** — yoksa ürettiği
  dosyalar bir sonraki işte kaynak sanılır ve çıktı kendini beslemeye
  başlar.
- Kaynak ya da çıktı dizini ayarlanmamışsa hiçbir şey yazılmaz.

### 12b.4 Uygulayıcı Değiştirilebilir — "Aider mı?" Sorusunun Cevabı

Kod düzenlemeyi fiilen yapan katman `core/kodlayicilar/` altındadır ve
değiştirilebilir — tıpkı model motorlarının değiştirilebildiği gibi.
Böylece "aider kullanalım mı" sorusu **geri dönülebilir** bir soru olur.

```yaml
kod:
  kodlayici: "ici"     # ya da "aider"
```

**`ici`** — kendi minimal halimiz, hiçbir yeni bağımlılık yok:

1. Modelden arama/değiştirme blokları istenir.
2. Bloklar tam metin eşleşmesiyle uygulanır. ARA metni bulunamazsa ya da
   birden fazla kez geçiyorsa uygulanmaz.
3. Hata modele geri beslenip **bir kez** daha denenir.
4. O da olmazsa tek dosyalık işlerde **tam dosya** moduna düşülür
   (yerel modeller kısmi düzenlemede sık tıkanır).
5. **Hepsi ya uygulanır ya hiçbiri:** bloklar önce bellekte denenir,
   biri bile tutmazsa hiçbir dosyaya dokunulmaz. Yarım düzenlenmiş dosya
   kalmaz.

**`aider`** — Aider'ı "beyin" değil "el" olarak kullanır. Tek seferlik ve
etkileşimsiz çağrılır (`--message`, `--yes-always`), yani "bir işi
başlatır ve bitirir" tanımına uyar. Aider'dan alınan: düzenleme biçimi
dayanıklılığı ve repo bağlamı. Aider'a bırakılmayan: hangi işin
yapılacağı kararı — o Dispatcher'ın işidir.

**`cikti` kipinde aider git'e hiç bulaşmaz.** Aider yerinde düzenleyen
bir araçtır, bu yüzden dosyalar önce çıktı klasörüne kopyalanır ve aider
o kopyalara `--no-git` ile çalıştırılır. Orijinal dosya da, deponun
geçmişi de değişmez — testte doğrulandı: iş sonunda `HEAD` aynı commit'te
kalıyor.

Aider kurulu değilse anlaşılır bir hata verilir; gövde çökmez.

**Hangisi?** `ici` ile başlanır. Tek/az dosyalı küçük düzenlemeler için
yeterlidir ve bağımlılık getirmez. Çok dosyalı refactoring, repo
bağlamı gereken işler ya da yerel modelin düzenleme biçiminde ısrarla
tıkandığı durumlarda `aider` hak eder. Karar geri dönülebilir olduğu
için bu veriyi toplamadan seçim yapmak gerekmez.

## 13. Komutlar

| Komut | İşi |
|---|---|
| `/proje <isim>` | projeye geç ya da yeni proje aç |
| `/projeler` | kayıtlı projeleri listele |
| `/durum` | aktif proje, aktif model, bağlam penceresi |
| `/model` | kurulu modelleri ve seçili rolleri göster |
| `/model hafif <ad>` | sohbet modelini kalıcı seç |
| `/model agir <ad>` | ağır işler modelini kalıcı seç |
| `/model olc` | tüm modelleri ölç, rol öner, güncelle |
| `/node` | kayıtlı Node'ları ve reddedilenleri göster |
| `/arayuz` | tarayıcı arayüzünü aç |
| `/node yaz <istek>` | işi parçalara ayırır, sorar, eksikleri yazar |
| `/node yukle <ad\|zip>` | Node'u ya da paketi kur |
| `/node yukle <ad> guncelle` | eskisini arşivleyip yenisini kur |
| `/node kurulu` | kurulu Node'ları künyeleriyle listele |
| `/node paketle <ad>` | paylaşılabilir .zip üret |
| `/node kaldir <ad>` | gelen kutusuna geri al |
| `/tetik` | kullanıcı tetikleyicilerini göster |
| `/kod` | kod dizini, uygulayıcı ve git durumu |
| `/kod dizin <yol>` | kaynak dizini ayarla (kalıcı) |
| `/kod cikti <yol>` | çıktı dizinini ayarla (kalıcı) |
| `/node yaz <istek>` | ağır modele Node taslağı yazdır |
| `/node taslak` | taslakları ve denetim sonucunu göster |
| `/node onayla <ad>` | taslağı onayla |
| `/mcp` | MCP sunucuları ve araç izinleri |
| `/mcp izin <arac>` | yazma yetkili MCP aracına izin ver |
| `/organ` | girdi organlarını listele |
| `/organ <ad> ac` / `kapa` | organı aç/kapat (kalıcı) |
| `/yardim` | komut listesi |
| `/exit` | kaydederek çık |

Var olan bir projenin adını komutsuz yazmak da o projeye geçer.

**Ctrl+C'nin iki anlamı vardır:**
- Cevap gelirken → yalnızca o isteği iptal eder, program kapanmaz.
- Girdi beklerken → kaydederek çıkar.

---

## 14. Testler

```bash
python3 -m unittest discover -s tests -v
```

418 test, ~5 saniye. Model hiç çağrılmaz (sahte istemci) ama dosya
sistemi gerçektir (geçici klasör). Kapsadıkları: hafıza yolunun çalışma
dizininden bağımsızlığı, klasör dışına yazma girişiminin reddi, Ctrl+C'de
veri kaybı olmaması, yarım cevabın korunması, kapanışta proje sorma,
arşiv rotasyonu, bağlam penceresi kırpması ile tam kaydın ayrışması, slot
zincirinin sırası, girdi kapısının organ varken ve yokken davranışı,
bozuk organın gövdeyi düşürmemesi, motor değiştirilebilirliği, model
seçiminin kalıcılığı ve iki oturumluk uçtan uca süreklilik.

---

## 15. Bilinen Sınırlar

Bunlar hata değil, bu tasarımın bilinçli sonuçlarıdır:

- Oturum özeti **ham döküptür** — modele "bunu özetle" diye
  sorulmaz. Akıllandırma sonraki aşamanın konusudur.
- Hangi konuşmanın hangi projeye ait olduğu **tahmin edilmez**;
  kullanıcı `/proje` ile ya da ismi yazarak seçer.
- `arsiv/` klasörü aranmaz, özetlenmez, temizlenmez — sadece birikir.
- Aynı hafıza klasörüne iki gövde aynı anda yazarsa son yazan kazanır.
  Tek kullanıcı için tasarlanmıştır, kilitleme yoktur.
- `guncel_durum.md` uzun oturumlarda büyür. Modele giden kısım
  sınırlıdır, yani bu büyüme bağlamı taşırmaz — yalnızca dosya büyür.

---

## 16. Özet

Gövde bitmiştir ve üzerine Dispatcher kurulmuştur. Bugün yaptığı iş:
*mesaj al → tetikleyici/Node/sohbet yollarından birine gönder → cevabı
döndür, bunu kararlı şekilde yap.*

Üzerine eklenecek her şeyin yeri hazırdır ve nereye bağlanacağı bellidir:

- **Motor değişimi** → `core/saglayicilar/` altına bir dosya + bir satır.
- **Sorulunca bakan organ** → slot'a `SlotHandler` olarak takılır.
- **Sürekli dinleyen organ** → girdi kapısına `GirdiOrgani` olarak
  bağlanır, kendi thread'inde çalışır.
- **Node** → `nodes/` klasörüne bir dosya; otomatik bulunur, denetlenir.
- **Plugin** → `pluginler/` klasörüne bir dosya; otomatik bulunur,
  hem menüden elle hem (`tetik_ifadesi` doluysa) Dispatcher'dan doğal
  dille çalıştırılabilir — Node'la aynı aday havuzunda (Bölüm 58).
- **Kendi komutun** → `tetikleyiciler.yaml`'a üç satır; model karar
  vermeden doğrudan çalışır.
- **Dispatcher** → yazıldı, slot'a takılı, kapatılabilir.
- **Kod düzenleyici** → `core/kodlayicilar/` altına bir dosya; `ici` ve
  `aider` hazır.

Hiçbiri gövdenin kendisini değiştirmez.
