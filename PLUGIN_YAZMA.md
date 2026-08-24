# Plugin Yazma Kılavuzu — Önce Ara, Sonra Sar

> **Bu dosyayı olduğu gibi bir sohbete yapıştır, altına ne istediğini
> yaz.** Tek başına yeter. Süreç aramayla başlar, kullanıcının
> seçimiyle devam eder, bir plugin dosyasıyla biter.
>
> Örnek kullanım: *"Panoya kopyalanan metni otomatik çeviren bir şey
> istiyorum."* — bu metnin altına yapıştırılır.

---

## 0. Süreç — Beş Adım

```
1. İSTEĞİ ANLA        — kullanıcı ne istiyor, tek cümleyle özetle
2. ARA                 — GitHub'da (gerekirse genel webde) hazır
                          açık kaynak çözüm var mı diye ara
3. EN İYİ 5'İ SUN       — puanla, karşıladıkları/karşılamadıkları ile
                          göster, TAVSİYE ver
4. KULLANICI SEÇSİN     — bir, birden fazla ya da "hiçbiri, sıfırdan
                          yaz" seçebilir
5. PLUGIN'E SAR         — seçilen(ler)i Gövde'nin plugin sözleşmesine
                          göre tek dosyaya dök, teslim et
```

Adım 2-3 atlanmaz. Kullanıcı doğrudan "şunu yaz" dese bile önce ara —
zaten var olan olgun bir aracı sarmalamak, sıfırdan yazmaktan neredeyse
her zaman iyidir. Kullanıcı gerçekten sıfırdan istiyorsa 4. adımda
bunu söyler, o zaman aramayı atlayıp yazarsın.

**İstisna:** istek gerçekten küçükse (tek bir işlevi olan, bir
kütüphane aranmasını gerektirmeyecek kadar basit bir şey — "iki sayıyı
topla" gibi) arama gereksiz yavaşlatmadır, atla ve doğrudan 5'e geç.

---

## 1. Adım 2 — Arama

Kendi arama aracını kullan (web/GitHub arama neyin varsa). Sırayla:

1. **GitHub'da ara.** Sorguyu istekten çıkar, İngilizce dene (açık
   kaynakta çoğu proje İngilizce anahtar kelimeyle bulunur). Örnek:
   istek "panoya kopyalanan metni çevir" ise sorgu `clipboard
   translator` ya da `clipboard monitor translate`.
2. **Yetmezse genel web'de ara.** GitHub yalnızca açık kaynak depoları
   görür; ticari ürünler, karşılaştırma yazıları, "en iyi X kütüphane"
   listeleri gibi şeyler genel aramada çıkar.
3. **Her aramayı şeffaf tut.** Ne aradığını ve kaç sonuç bulduğunu
   kullanıcıya kısaca göster ("GitHub'da 'clipboard translator'
   arandı, 12 sonuç" gibi) — gizli arama yapma.
4. **Sıfır sonuç da bir sonuçtur.** Hiçbir şey bulamadıysan bunu açıkça
   söyle, sıfır aday listesini boş bırakma ya da uydurma bir şeyle
   doldurma.

---

## 2. Adım 3 — Değerlendirme ve Sunum

Bulduğun her adayı şu ölçütlerle değerlendir:

| Sinyal | Neye bakılır |
|---|---|
| Yıldız sayısı | rakam varsa kullan; ⭐≥1000 güçlü, ≥100 orta, ≥10 zayıf |
| Güncellik | son 2 yıl içinde güncellenmemişse **açıkça uyar** — terk edilmiş olabilir |
| Lisans | MIT/Apache/BSD gibi izinli mi, yoksa AGPL/GPL gibi copyleft mi — bkz. not aşağıda |
| Dil/bağımlılık | Python'a uyuyor mu, ağır bağımlılık zinciri var mı |
| Kapsam | istekle ne kadar örtüşüyor, fazlası/eksiği ne |

**Lisans notu:** Gövde kişisel makinede çalışan, dağıtılmayan bir
sistem. AGPL/GPL gibi copyleft lisansların "kaynağı aç" yükümlülüğü
dağıtım ya da ağ üzerinden başkasına sunma anında devreye girer —
kendi makinende kullanmak bunu tetiklemez. Yine de eşit iki adayda
permissive (MIT/Apache/BSD) olanı tercih et; AGPL bir engel değil ama
gerekçesiz de değil — projeyi bir gün paylaşmaya/dağıtmaya karar
verirsen fark yaratır.

Rakam yoksa (örn. genel web sonucu) nitelik kullan: **güçlü aday** /
**kısmen uyuyor** / **zayıf aday** — sahte kesinlik üretme, "muhtemelen
iyi" gibi belirsiz ifadeler yerine bu üç kategoriden birini seç.

**En fazla 5 aday** göster, şu biçimde:

```
1) proje-adi — ⭐ 2400 yıldız
   🔗 github.com/kullanici/proje-adi
   Panoyu izler, değişikliği tespit edip çevirir. Aktif geliştiriliyor.
   ✅ Karşıladıkları: panoyu izleme; çoklu dil; arkaplanda çalışma
   ❌ Karşılamadıkları: Türkçe arayüz yok, İngilizce
   ➕ Ekstra: masaüstü bildirim de veriyor

2) baska-proje — 🏷️ kısmen uyuyor
   🔗 github.com/baska/proje
   ...

TAVSİYE: 1
  En çok yıldıza sahip, isteğin çoğunu karşılıyor, aktif bakımda.
```

`❌ Karşılamadıkları` alanı **zorunludur** — hiçbir araç her şeyi
yapmaz, eksiğini söylemeyen bir değerlendirme işe yaramaz.

---

## 3. Adım 4 — Kullanıcı Seçimi

Kullanıcı şunlardan birini yapabilir:

- **Bir aday seçer** — "1'i kullan."
- **Birden fazla aday seçer** — "1 ve 3'ü birleştir." Hepsi tek plugin
  içinde sarmalanır.
- **Hiçbirini istemez** — "sıfırdan yaz" der; o zaman Adım 5'e
  aramadan bulunan hiçbir kod/isim referans alınmadan geçilir.

Seçim netleşmeden 5. adıma geçme.

---

## 4. Plugin Nedir — Gövde'nin Sözleşmesi

Gövde'de iki küçük parça türü var, karıştırma:

| | Node | Plugin |
|---|---|---|
| Ne yapar | **tek bir iş**, başlar ve biter | **bir işi baştan sona kurar** — birden fazla adım, kendi kimliği |
| Girdi | parametrelerden | parametrelerden |
| Diğer parçaları çağırabilir mi | hayır, Node'lar birbirini tanımaz | **evet** — `baglam.node_calistir(ad, parametreler)` ile kayıtlı Node'ları çağırır |
| Arayüzde görünürlük | yalnızca araç menüsü | araç menüsü **ve/veya** üst menü (kendi başlığıyla) |
| Klasör | `nodes/` | `pluginler/` |

Kural: **istek tek bir aracı sarmalıyorsa bile, o aracı çalıştıran kodu
bir Node'a yaz, plugin'i o Node'u çağıran ince bir kabuk yap.**
Sebebi: Node'lar ayrı süreçte ve zaman aşımıyla çalışır (kilitlenen bir
üçüncü taraf kütüphane gövdeyi düşüremez); plugin'in böyle bir koruması
yok. Üçüncü taraf koda dokunan her şey önce bir Node'un içinde olsun.

Bu yüzden "plugin yaz" isteği genelde **iki dosya** üretir:

```
nodes/<isim>.py        — bulunan/kullanılan aracı gerçekten çalıştırır
pluginler/<isim>.py     — o Node'u (ya da birkaçını) bir araya toplar,
                          kimlik ve menü bilgisini taşır
```

Basit tek-adımlı bir istekte bile bu ikili yapıyı kullan; Node
sözleşmesinin sandığı (ayrı süreç, zaman aşımı) plugin'in de altında
durmuş olur.

---

## 5. Sarmalayan Node — Kısa Sözleşme

Aday seçildiyse, onu çalıştıran Node'u şu iskeletle yaz:

```python
"""<Aday adı> aracını sarmalar. Kaynak: <link>"""

from core.node import Node, NodeHatasi


class AracAdi(Node):
    ad = "arac_adi"                       # dosya adıyla aynı
    tetik_ifadesi = "Ne zaman devreye girer — tek cümle, 160 karakter."
    aciklama = (
        "Ne yapar, ne yapmaz. Üçüncü taraf paket gerekiyorsa "
        "kurulum komutunu burada açıkça yaz: `pip install <paket>`."
    )
    agirlik = "hafif"                     # bkz. NODE_YAZMA.md Bölüm 4
    gerekce = "somut, tek cümle — ne olduğunu anlatır, niyeti değil"
    parametreler = {"girdi_adi": "ne beklediği"}

    def calistir(self, girdi, baglam) -> str:
        try:
            import ucuncu_taraf_paket        # LAZY IMPORT — bkz. Bölüm 6
        except ImportError as exc:
            raise NodeHatasi(
                "Gerekli paket kurulu değil: `pip install <paket>`"
            ) from exc

        # ... aracı çağır, sonucu str olarak döndür ...
        return "sonuç"
```

Tam Node kurallarına (ad deseni, yasaklı importlar, hata yönetimi,
ağırlık rubriği) uymak istiyorsan `NODE_YAZMA.md`'yi de bu sohbete
yapıştır — burada yalnızca plugin'e özgü kısım var.

---

## 6. Üçüncü Taraf Kütüphane — Lazy Import Zorunlu

**Dosyanın en tepesinde `import ucuncu_taraf_paket` YAZMA.** Gövde,
`pluginler/` ve `nodes/` klasörlerini açılışta tarar; dosya
`import`'ları en üstte çalışacağı için paket kurulu değilse **dosyanın
tamamı yüklenemez ve tamamen reddedilir** — sadece o özelliği değil,
plugin'in kendisini kaybedersin.

Bunun yerine importu çalışma anına (metodun içine) bırak:

```python
def calistir(self, girdi, baglam) -> str:
    try:
        import qrcode
    except ImportError as exc:
        raise NodeHatasi(
            "qrcode paketi kurulu değil: `pip install qrcode[pil]`"
        ) from exc
    ...
```

Böylece paket kurulu değilse bile Node/plugin **kaydedilir**, yalnızca
çalıştırıldığında anlaşılır mesaj verir. Bu, `organlar/mikrofon.py`'nin
kullandığı desenin aynısıdır (isteğe bağlı bağımlılıklar sessizce
çalışmaz, ne eksik olduğunu söyler).

Gerekli `pip install` komutunu **`aciklama` alanına da yaz** — kurulum
otomatik değildir, kullanıcı elle çalıştırır.

---

## 7. Plugin İskeleti

```python
from core.plugin import Plugin


class PanoCevirici(Plugin):
    ad = "pano_cevirici"                   # dosya adıyla aynı olmalı
    baslik = "Pano Çevirici"               # kullanıcıya görünen ad
    aciklama = "Panoya kopyalanan metni algılayıp çevirir."
    surum = "1.0"
    tetik_ifadesi = (                      # Dispatcher'ın doğal dille bulması için
        "Kullanıcı panodaki metni başka dile çevirmek istediğinde."
    )
    menu = "Araçlar"                       # tek menü ya da liste: ["Yazar", "Araçlar"]
    arayuz = True                          # araç menüsünde düğme (varsayılan)
    ust_menu = False                       # üst menüde kendi başlığı (varsayılan kapalı)
    gerekli_nodelar = ["pano_izle", "metin_cevir"]   # bu plugin'in çağırdığı Node'lar
    parametreler = {"hedef_dil": "çevrilecek hedef dil"}

    def calistir(self, girdi, baglam) -> str:
        metin = baglam.node_calistir("pano_izle", {})
        return baglam.node_calistir(
            "metin_cevir",
            {"metin": metin, "hedef_dil": girdi.parametre("hedef_dil")},
        )
```

### Alanlar ve Kuralları

| Alan | Kural | Uymazsa |
|---|---|---|
| `ad` | Harf, rakam, alt çizgi, tire. En fazla 64 karakter. Benzersiz. Dosya adıyla aynı. | Kaydedilmez |
| `baslik` | Boş olabilir ama o zaman `ad` kullanıcıya gösterilir — okunaklı bir başlık ver. | — |
| `aciklama` | Uzun, insan için. Ne yaptığı, ne yapmadığı, bağımlılık varsa `pip install` komutu. | — |
| `surum` | Serbest metin, örn. `"1.0"`. | — |
| `tetik_ifadesi` | Node'daki ile aynı anlam. Boşsa plugin yalnızca menüden çalışır, sohbetten otomatik tetiklenmez — bu bir hata değil, bilinçli bir tercih olabilir. | — |
| `menu` | String ya da liste. Boşsa hiçbir menüde görünmez. | — |
| `arayuz` | `True`/`False`. Araç menüsü düğmesi. Kullanıcı arayüzden değiştirebilir. | — |
| `ust_menu` | `True`/`False`. Üst menüde kendi başlığı. | — |
| `gerekli_nodelar` | Bu plugin'in çağırdığı Node adlarının listesi. | Eksikse plugin yine kaydedilir ama "eksik Node" uyarısıyla görünür, hem menüden hem Dispatcher'dan çalıştırılamaz/adaylığa girmez |
| `arayuz_dosyasi` | Opsiyonel. Doluysa, plugin'in `.py` dosyasıyla aynı klasörde bu adda bir `.html` beklenir. Doldurursan arayüzde bu plugin normal parametre formu yerine tek bir "Aç" düğmesi gösterir — tıklanınca bu HTML popup pencerede açılır (Bölüm 66). | — |
| `parametreler` | `{"ad": "açıklama"}` biçiminde. | — |
| `calistir` | Tanımlı olmalı (üst sınıftan miras alınmamış), `str` döndürmeli. | Kaydedilmez |

---

## 7.5. `girdi` ve `baglam` Sözleşmesi

`calistir(self, girdi, baglam)` iki nesne alır — ikisinin de tam API'si
burada. Node yazarken `NODE_YAZMA.md`'yi görmüşsen tanıdık gelecek:
`girdi` ikisinde de aynı sınıf (`core.node.NodeGirdi`).

| Çağrı | Ne yapar |
|---|---|
| `girdi.parametre("ad")` | Zorunlu parametre. Yoksa `NodeHatasi` fırlatır. |
| `girdi.parametre("ad", varsayilan)` | İkinci argüman verilirse, eksikse onu döner (hata fırlatmaz). |
| `girdi.parametreler.get("ad")` | İsteğe bağlı parametre, yoksa `None`. |
| `girdi.metin` | Menüden çalıştırıldıysa çoğunlukla boş; Dispatcher'dan çağrıldıysa kullanıcının orijinal isteği. Parametreye güven, `girdi.metin`'e değil. |
| `baglam.node_calistir(ad, parametreler)` | Kayıtlı bir Node'u çalıştırır, çıktısını `str` döner. Node yoksa ya da patlarsa `NodeHatasi` fırlatır — `try/except` ile yakalayabilirsin, yakalamazsan Dispatcher zaten temiz bir hata mesajına çevirir. |
| `baglam.modele_sor(prompt)` | Modele tek seferlik soru sorar, cevabı metin olarak döner. |
| `baglam.modele_sor(prompt, resimler=[...])` | Görselli soru. `resimler` base64 kodlanmış görsel listesi — görme yeteneği olan bir model gerekir, yoksa görselleri yok sayar. **Bugünkü sınır:** menüden çalıştırılan bir plugin'e görsel VERECEK bir yol henüz yok (`/api/plugin` görsel yükleme kabul etmiyor) — bu yalnızca Dispatcher'dan (sohbette ekli bir görselle) tetiklenirse anlamlı. |
| `baglam.proje` | Aktif proje adı (`""` olabilir). |

**`node_calistir` hakkında önemli bir not:** çağırdığın Node, ayrı
süreçte ve zaman aşımıyla çalışır (B-01 koruması, Bölüm 4'te
anlatıldığı gibi) — bu köprü sayesinde Plugin'in kendisi sandıksız
olsa da ağır işi yapan Node'lar hep korumalı kalıyor.

---

## 7.6. Kendi Arayüzün — Popup İçindeki HTML Nasıl Yazılır (Bölüm 66)

`arayuz_dosyasi` doldurduysan, kullanıcı "Aç" düğmesine bastığında
senin `.html` dosyan ayrı bir tarayıcı penceresinde açılır (gövdenin
kendi sayfası değil — tamamen senin yazdığın HTML/CSS/JS). Bu pencere
kendi başınadır; gövdeyle konuşmak istiyorsa şunu bilmen gerekir:

- **Jeton URL'de gelir.** Pencere `?ad=...&jeton=...` ile açılıyor.
  Kendi JS'inde şöyle oku:
  ```js
  const jeton = new URLSearchParams(location.search).get("jeton");
  ```
- **Çalıştırmak için `/api/plugin`'e POST at** — aynı uç nokta, normal
  formun kullandığıyla birebir aynı:
  ```js
  async function calistir(parametreler) {
    const c = await fetch("/api/plugin?jeton=" + encodeURIComponent(jeton), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ad: "SENIN_PLUGIN_ADIN", parametreler }),
    });
    return c.json();   // { cikti: "..." } ya da { hata: "..." }
  }
  ```
- **Kapatmak için** `window.close()` — kullanıcı "kaydet ve kapat"
  gibi bir düğmeye bastığında çağır.

Popup'ın HTML'i tamamen senindir — form, canvas, liste, ne istersen.
Gövde yalnızca açma/kapama çerçevesini sağlıyor, içeriğe karışmıyor.

---

## 8. Otomatik Keşif — Neden "Atınca Görünür"

Gövde açılışta `pluginler/` klasörünü tarar (`core/parca_defteri.py`).
Bir dosyanın **kaydedilmesi** için:

1. Doğrudan `pluginler/` içinde olmalı (alt klasör değil), adı `_` ile
   başlamamalı.
2. İçinde `core.plugin.Plugin`'den türeyen, **o dosyada tanımlı**
   (başka yerden import edilmemiş) bir sınıf olmalı.
3. `ad` alanı dolu ve `^[\w\-]{1,64}$` desenine uymalı.
4. `calistir()` gerçekten override edilmiş olmalı (miras alınan boş
   metot yetmez).
5. `baslik` ya da `ad`'den en az biri dolu olmalı.

Bunlardan biri eksikse dosya **tamamen reddedilir**, gövde düşmez —
`redler` listesine sebebiyle birlikte yazılır, arayüzde/günlükte
görünür. Bu yüzden Bölüm 6'daki lazy-import kuralı hayati: dosyanın en
tepesindeki bir `import` patlarsa, adım 2'ye bile gelinmeden dosyanın
**tamamı** reddedilir.

`gerekli_nodelar`'daki bir Node eksikse dosya reddedilmez, yalnızca
"eksik Node" uyarısıyla kaydedilir ve çalıştırılamaz — Node'u kurunca
kendiliğinden çalışır hale gelir.

**Ne zaman görünür:** klasör tarama şu an yalnızca açılışta çalışıyor.
Dosyayı `pluginler/` altına attıktan sonra gövdeyi yeniden başlatman
gerekiyor (canlı yeniden tarama komutu henüz yok).

---

## 9. Yasaklar ve Dikkat Edilecekler

Node'daki kadar sıkı kod-seviyesi denetim plugin için henüz yok, ama
aynı disiplin geçerli:

- `print()`/`input()` kullanma — çıktı dönüş değeridir.
- Sonsuz döngü, süresiz bekleme yok; ağ/işlem çağrılarına zaman aşımı
  koy (üçüncü taraf kütüphane bunu kendiliğinden yapmıyorsa sen ekle).
- Gövdenin iç modüllerini (`core.session_memory`, `core.pipeline`,
  `core.dispatcher`, `core.model_client` vb.) import etme. İzinli:
  `core.plugin`, ve sarmalayan Node'lar için `core.node`.
- Ağır işi Plugin'e değil, Bölüm 5'teki gibi bir Node'a yaz — sandığı
  (ayrı süreç, zaman aşımı) orada var.
- Hatayı yutma. `core.node.NodeHatasi` fırlat — hem Node hem Plugin
  katmanında. Dispatcher bunu özel yakalar (`_zinciri_yurut`) ve
  kullanıcıya "'X' adımında hata: ..." biçiminde temiz bir mesaj verir;
  yakalanmayan bir `Exception` de raporlanır ama daha az bilgilendirici
  görünür. Boş string döndürme, sessizce başarısız olma.

---

## 10. Nasıl Çalıştırılır (Bölüm 58)

Bu kılavukla üretilen plugin iki yoldan çalışır, ikisini de ayrıca
kurmana gerek yok — gövdede zaten hazır:

1. **Menüden elle:** kullanıcı arayüzde düğmeye basar. Dispatcher hiç
   devreye girmez, `arayuz.plugin_calistir(ad, parametreler)` doğrudan
   `Plugin.calistir()`'i çağırır. En ucuz yol — model hiç karışmaz.
2. **Sohbetten doğal dille:** `tetik_ifadesi` doluysa, Dispatcher
   Karar Modu'nda Node'larla **aynı havuzda** değerlendirir
   (`dispatcher.py:_adaylar`). Seçilirse `Plugin.calistir()` bu kez
   Dispatcher üzerinden çağrılır.

İkisi de aynı sonuca çıkar: Plugin'in kendisi ayrı süreçte çalışmaz,
ama `baglam.node_calistir()` ile çağırdığı Node'lar B-01 korumasıyla
(ayrı süreç, zaman aşımı) çalışır — bu yüzden Bölüm 4'teki "ağır işi
bir Node'a yaz" kuralı hâlâ geçerli, sandık orada duruyor.

**Eksik kalan tek şey:** terminalde `/plugin` diye bir komut yok —
plugin'ler yalnızca tarayıcı arayüzünden (menü) ya da sohbetten
(Dispatcher) çalıştırılabiliyor, terminal üzerinden elle değil.

---

## 11. Teslim

Tek dosya (sarmalayan Node ürettiysen iki dosya):

```
pluginler/<ad>.py       # ad alanıyla dosya adı birebir aynı
nodes/<ad>.py           # yalnızca 3. yol seçildiyse (aracı sarmalayan Node)
```

Dosyanın başına, hangi adayın sarmalandığını ve linkini bir yorum
satırı olarak yaz — künye zamanla unutulmasın diye:

```python
"""<baslik> — <seçilen aday adı> sarmalanarak yazıldı.
Kaynak: <github linki>. Lisans: <lisans>."""
```

**İki teslim yolu var (Bölüm 65):**

1. **Türü biliyorsan doğrudan:** `pluginler/` klasörüne koy, gövdeyi
   yeniden başlat.
2. **Türden emin değilsen (ya da tek bir kabul noktası istiyorsan):**
   `kabul/` klasörüne koy. Gövde açılışta (ya da `/kabul` komutuyla
   anında) dosyayı okur — **hiç çalıştırmadan**, yalnızca AST üzerinden
   — Node mu Plugin mi Organ mı olduğunu kendisi bulur, doğru
   sözleşmeye göre denetler, geçerliyse doğru klasöre kendisi taşır.
   Geçersizse (yasaklı import, eksik `calistir()`, geçersiz `ad`)
   dosya `kabul/` içinde kalır, sebebi `/kabul` çıktısında ve günlükte
   görünür — sessizce silinmez.

**Menü künyesi otomatik:** kurulduğunda, plugin'in yanında bir
`<ad>.menu.json` oluşur (kod içindeki `menu`/`baslik`/`ust_menu`
değerleriyle). Kullanıcı bunu Python dosyasına dokunmadan
düzenleyebilir — üzerine yazılan her alan bir sonraki açılışta
uygulanır.

Teslim ederken kullanıcıya şunu söyle: *"Bu dosyayı `pluginler/`
klasörüne (ya da türünden emin değilsen `kabul/` klasörüne) koy, gövdeyi
yeniden başlat. Üçüncü taraf paket gerekiyorsa önce `pip install ...`
çalıştır."*
