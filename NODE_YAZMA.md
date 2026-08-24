# Node Yazma Kılavuzu

> **Bu dosyayı olduğu gibi bir sohbete yapıştırıp altına ne istediğini
> yazabilirsin.** Tek başına yeter; başka hiçbir dosyaya bakmaya gerek
> yok. Buradaki kuralların hepsi gerçek koddaki denetimlerin birebir
> karşılığıdır — uymayan Node ya kaydedilmez ya da uyarı alır.

---

## 1. Node Nedir

Node, "Gövde" adlı bir sistemde belirli bir işi yapan küçük ve bağımsız
bir Python sınıfıdır. Girdi alır, iş yapar, çıktı üretir. Bir görevi
başlatır ve **bitirir**.

Node bir "organ" değildir. Organ algılar ve aktarır, karar vermez; Node
bir eylemdir. Yazmadan önce sor: *bu bir algılama mı, yoksa bir görev
mi?* Cevap "algılama" ise bu Node olmamalı.

Node'lar birbirini **tanımaz**. Bir Node başka bir Node'u çağıramaz,
import edemez. Zincirleme işi Dispatcher yapar: bir Node'un çıktısını bir
sonrakinin girdisine o bağlar.

---

## 2. İskelet

```python
from core.node import Node, NodeHatasi


class BuyukHarf(Node):
    ad = "buyuk_harf"
    tetik_ifadesi = "Bir metni büyük harfe çevirmek gerektiğinde."
    aciklama = "Verilen metni büyük harfe çevirir. Biçimlendirmeye dokunmaz."
    agirlik = "hafif"
    gerekce = "tek satır dönüşüm, dosya yok, model çağrısı yok"
    parametreler = {"metin": "büyük harfe çevrilecek metin"}

    def calistir(self, girdi, baglam) -> str:
        return girdi.parametre("metin").upper()
```

Dosya adı Node'un `ad` alanıyla aynı olmalı: `nodes/buyuk_harf.py`.
Dosyada tek bir Node sınıfı bulunur.

---

## 3. Alanlar ve Kuralları

| Alan | Kural | Uymazsa |
|---|---|---|
| `ad` | Harf, rakam, alt çizgi, tire. En fazla 64 karakter. Benzersiz. | Kaydedilmez |
| `tur` | `"plugin"` (varsayılan) ya da `"mod"`. | Kaydedilmez |
| `menu` | Arayüzde hangi menüde görünsün. **Boşsa görünmez.** | Kaydedilmez (mod ise) |
| `etiket` | Düğmede yazan metin. Boşsa `ad` kullanılır. | — |
| `tetik_ifadesi` | **Tek cümle**, en fazla **160 karakter**. | Kaydedilmez |
| `aciklama` | Uzun, insan için. Ne yaptığı ve neyi yapmadığı. | — |
| `agirlik` | Tam olarak `"hafif"` ya da `"agir"`. Başka değer yok. | Kaydedilmez |
| `gerekce` | En az **12 karakter** ve en az **3 kelime**. Somut olmalı. | Kaydedilmez |
| `parametreler` | `{"ad": "açıklama"}` — anahtar da değer de metin. Yoksa `{}`. | Kaydedilmez |
| `calistir` | Tanımlı olmalı, `str` döndürmeli. | Kaydedilmez |

### Ad ne yaptığını söylesin, neyle yaptığını değil

Bu kural Node'u sök-tak yapan şeydir.

- İyi: `resim_metne`, `metin_ozetle`, `ders_notu_yap`
- Kötü: `tesseract_ocr`, `qwen_ozet`, `pillow_kucult`

Sebep: motoru değiştirdiğinde ikinci türden adlar **yalan olur**. `resim_metne`
Node'unun içindeki OCR kütüphanesini değiştirebilirsin, adı doğru kalır ve
hiçbir tetikleyiciyi düzeltmen gerekmez.

### `tur`: plugin mi, mod mu

| | `plugin` (varsayılan) | `mod` |
|---|---|---|
| Tek başına çalışır mı | evet, parametreleriyle | hayır |
| Girdisi nereden gelir | parametrelerden | hep bir önceki adımdan |
| Zinciri başlatabilir mi | **evet** | **hayır** |

Ölçüt basit: **bu adımı tek başına isteyebilir miyim?** Evet ise plugin.

`mod` bir kısıttır, o yüzden varsayılan değildir — kısıtı açıkça yazan
üstlenir. Dispatcher bir modu zincirin ilk adımı olarak seçmez,
tetikleyici de doğrudan bir modu gösteremez.

Hiç parametresi olmayan bir Node muhtemelen bir moddur: girdisi ancak
`girdi.metin` üzerinden, yani bir önceki adımdan gelebilir.

### `menu`: arayüzde görünmek

Node'lar arayüzde **kendiliğinden belirmez**. Görünmesini istiyorsan bir
menü adı yaz:

```python
menu = "Üretim"
etiket = "Resim Üret"
```

Her Node'un düğmesi olması gerekmez: satır sayan bir Node menüde yer
kaplar, resim üreten bir Node yer hak eder. Menüsüz Node'lar yine
çalışır — Dispatcher onları sohbetten seçer.

Bir `mod` menüye konamaz; tek başına çalışamadığı için düğmesi olamaz.

### `tetik_ifadesi` neden bu kadar önemli

Dispatcher'ın modele gönderdiği **tek alan** budur. Model hangi Node'u
seçeceğine buna bakarak karar verir. Uzun ve belirsiz yazarsan yanlış
Node seçilir. "… gerektiğinde." biçiminde, kısa ve ayırt edici yaz.

Kötü: `"Bu node dosyalarla ilgili çeşitli işlemler yapabilir."`
İyi: `"Bir dosyanın satır sayısını öğrenmek gerektiğinde."`

---

## 4. Ağırlık Kararı — Puanlama Rubriği

Ağırlık **Node'a göre** belirlenir, kategoriye göre değil. "Kod yazan her
Node ağırdır" gibi toptan kural yanlıştır. Kararı yoruma bırakmamak için
rubrik şudur:

**NESNEL** — biri bile "evet" ise doğrudan `agir`, puanlamaya gerek yok:

1. Birden fazla dosyaya yazma var mı?
2. Birden fazla model çağrısı var mı?
3. Birbirine bağımlı birden fazla adım var mı?

**SEZGİSEL** — nesnel kriterlerin hiçbiri tetiklenmediyse puanla,
toplam **2 ve üzeri** ise `agir`:

4. Çalışma zamanı dallanması var mı? **+1**
5. Kapsam girdiye göre büyüyebilir mi? **+1**
6. Geri dönüşü zor bir yan etki riski var mı? **+1**

`gerekce` alanına **hangi kriterin tetiklendiğini** yaz. Örnek:
`"2 dosyaya yazma (nesnel 1), dallanma var"`.

Basit bir find-replace Node'u hafif, çok dosyalı bir refactoring Node'u
ağırdır — ikisi de "kod yazma" kategorisinde olsa bile.

Ağırlık, Node yazıldığı anda **bir kez** belirlenir; çalışma anında
yeniden sorgulanmaz.

### Basitlik varsayılan konumdur

İki çözüm de işi görüyorsa, **daha az hareketli parçası olan kazanır**.
Bu, aşırı mühendisliğe karşı varsayılan konumdur — "ileride lazım
olabilir" diye eklenen esneklik, bugün ödenen bir bedeldir.

### Önce algoritmik, modele son çare

Görevin bir kısmı model çağrısı olmadan çözülebiliyorsa (karşılaştırma,
regex, dosya/string işlemi) **önce onu algoritmik yap**. Modele yalnızca
gerçekten gerekiyorsa başvur — yargı, doğal dil değerlendirmesi gibi.

Her şeyi tek bir `modele_sor()` çağrısına yıkmak, ucuz ve kesin bir
kontrolü atlamak demektir. Hem yavaşlatır hem sonucu güvenilmez yapar.

---

## 5. Gerekçe — En Sık Yapılan Hata

Her ağırlık ataması somut bir gerekçe taşır. Bu kural, "ne olur ne olmaz"
diye her şeyi ağır işaretleme eğilimine karşı konmuştur.

**Geçerli** — Node'un ne yaptığını söyler:
- `"tek dosya okuma, model çağrısı yok"`
- `"çok adımlı refactoring, birden fazla dosyaya yazma"`
- `"harici komut çalıştırır, çıktısı ayrıştırılır"`

**Geçersiz** — yalnızca niyet beyanı, Node kaydedilmez:
- `"güvenli olsun"` · `"emin olmak için"` · `"her ihtimale karşı"`
- `"gerekebilir"` · `"olur da"` · `"garanti olsun"` · `"ne olur ne olmaz"`

Bu ifadeler geçse bile sistem uyarı basar. Gerekçe, işin **ne olduğunu**
anlatmalı; niyetini değil.

---

## 6. `calistir` Sözleşmesi

```python
def calistir(self, girdi, baglam) -> str:
```

### Parametre türleri

`parametreler` iki biçimde yazılabilir, ikisi de geçerlidir:

```python
# Kısa — her şey metin kutusu
parametreler = {"metin": "özetlenecek metin"}

# Uzun — arayüzün doğru alanı çizebilmesi için
parametreler = {
    "resim": {"aciklama": "işlenecek resim", "tur": "dosya"},
    "boyut": {"aciklama": "kenar uzunluğu", "tur": "sayi", "varsayilan": "512"},
    "kip":   {"aciklama": "çıktı kipi", "tur": "secim",
              "secenekler": ["hızlı", "kaliteli"]},
    "not":   {"aciklama": "ek not", "zorunlu": False},
}
```

Türler: `metin`, `uzunmetin`, `dosya`, `sayi`, `secim`.
`secim` kullanıyorsan `secenekler` listesi **zorunludur**.

Tür yalnızca **arayüzü** ilgilendirir. Node'a her zaman metin gelir —
`girdi.parametre("boyut")` bir string döner. Sayıya çevirmek Node'un
işidir.

### `girdi`

| | Ne verir |
|---|---|
| `girdi.parametre("ad")` | Zorunlu parametre. Yoksa kendisi `NodeHatasi` fırlatır. |
| `girdi.parametreler.get("ad")` | İsteğe bağlı parametre. |
| `girdi.metin` | Kullanıcının isteği ya da bir önceki Node'un çıktısı. |

Parametre boşsa `girdi.metin`'e düşmek makul bir davranıştır:

```python
metin = (girdi.parametreler.get("metin") or girdi.metin or "").strip()
if not metin:
    raise NodeHatasi("Özetlenecek metin yok.")
```

### `baglam`

| | Ne verir |
|---|---|
| `baglam.modele_sor(prompt)` | Modele tek seferlik soru sorar, cevabı metin olarak döner. |
| `baglam.proje` | Aktif proje adı (ya da `None`). |
| `baglam.kod` | Kod yazma yetkisi. Yalnızca gerçekten gereken Node'lar kullanır; ayarlanmamışsa `None`. |

**Node kendi modelini seçemez.** `modele_sor`, Node'un kendi
ağırlığındaki modeli kullanır. Doğrudan HTTP isteği atmak, kendi
istemcini kurmak yasaktır.

### Dönüş

Her yoldan `str` döndür. Çıktın ya kullanıcıya gösterilir ya da
zincirdeki sonraki Node'un girdisi olur. Uzun çıktıyı **kırp** — sonraki
adıma 200 sayfa metin geçirme.

---

## 7. Hata Yönetimi

```python
raise NodeHatasi(f"Dosya bulunamadı: {yol}")
```

- Hatayı **yutma**, boş string döndürme.
- Mesaj anlamlı olsun; kullanıcı bunu görecek.
- Dispatcher hatayı yakalar, zinciri durdurur, o ana kadar tamamlanan
  adımları gösterir ve hangi adımda patladığını söyler.

---

## 8. Yasaklar

Bunlar Node'un kaydedilmesini engeller:

- **Başka bir Node'u import etmek** (`from nodes... import ...`).
- **Gövdenin iç modüllerini import etmek**: `core.session_memory`,
  `core.persistent_memory`, `core.pipeline`, `core.io_interface`,
  `core.config`, `core.dispatcher`, `core.model_client`, `core.node_yazar`.

İzinli tek import: `from core.node import Node, NodeHatasi`
(gerekirse `YenidenPlanla`).

Bunlar engellemez ama **uyarı listesine girer** — insan gözden geçirsin
diye: `subprocess`, `os.system`, `os.popen`, `os.remove`, `os.unlink`,
`shutil.rmtree`, `eval`, `exec`, `compile`, `__import__`, `socket`,
`requests`, `urllib`, `httpx`.

Gerçekten gerekiyorsa kullan, ama `gerekce` alanında bunu açıkça söyle.

Ayrıca:
- `print()` veya `input()` kullanma. Çıktın dönüş değerindir.
- Sonsuz döngü, süresiz bekleme yok. Ağ/işlem çağrılarına zaman aşımı koy.
- Standart kütüphaneyi tercih et. Yeni bir paket gerekiyorsa `aciklama`
  alanında belirt.

---

## 9. Yeniden Planlama (nadir)

Node çalışırken "bu aslında bambaşka bir işmiş" sonucuna varırsa:

```python
from core.node import YenidenPlanla
raise YenidenPlanla("bu aslında kod yazma işiymiş", "kod yaz: ...")
```

Dispatcher yeniden planlar. Bu bir **istisnadır**, normal akış değildir.
Sınıflandırma yapan Node'lar dışında neredeyse hiç kullanılmaz.

---

## 10. Tam Örnek — Modeli Kullanan Node

```python
"""Verilen metni modele özetletir."""

from core.node import Node, NodeHatasi

AZAMI_GIRDI = 50_000


class MetinOzetle(Node):
    ad = "metin_ozetle"
    tetik_ifadesi = "Bir metni ya da dosya içeriğini özetlemek gerektiğinde."
    aciklama = (
        "Kendisine verilen metni özetler. Zincirde dosya okuyan bir "
        "Node'un çıktısını girdi olarak alabilir. Dosya okumaz, yazmaz."
    )
    agirlik = "hafif"
    gerekce = "tek model çağrısı, dosya yazma yok, tek adım"
    parametreler = {
        "metin": "özetlenecek metin (boşsa önceki adımın çıktısı kullanılır)"
    }

    def calistir(self, girdi, baglam) -> str:
        metin = (girdi.parametreler.get("metin") or girdi.metin or "").strip()
        if not metin:
            raise NodeHatasi("Özetlenecek metin yok.")
        if len(metin) > AZAMI_GIRDI:
            metin = metin[:AZAMI_GIRDI] + "\n(...kırpıldı...)"
        return baglam.modele_sor(
            "Aşağıdaki metni Türkçe ve kısa şekilde özetle. "
            "Yalnızca özeti yaz, başka bir şey ekleme.\n\n" + metin
        )
```

---

## 11. Yazdıktan Sonra

Dosyayı `nodes/<ad>.py` olarak kaydet. Gövde açılışta klasörü tarar ve
Node'u bulur. `/node` komutu kayıtlıları ve **reddedilenleri sebebiyle**
listeler — bir şey tutmadıysa cevap orada.

Node yalnızca şu iki yoldan çalışır:
1. Dispatcher `tetik_ifadesi`'ne bakarak seçer.
2. `tetikleyiciler.yaml`'a bir kural yazarsın ve model kararı olmadan
   doğrudan çalışır:

```yaml
- de: "şunu özetle"
  calistir: metin_ozetle
  parametreler:
    metin: "{kalan}"
```

---

## 12. Tek İş Kuralı

Bir Node **tek** bir iş yapar. "Fotoğrafları metne çevir, özetle, ders notu
yap" üç iştir, bir Node değil.

Bir adayın ayrı iş olup olmadığını iki soruyla ölçersin:

1. **Bu adımı tek başına isteyeceğim olur mu?**
2. **Bu adımı bir gün başka bir uygulamayla değiştirmek isteyebilir miyim?**

İkisine de "evet" ise ayrı bir Node olmalı.

Örnek: `resim_metne` + `metin_ozetle` + `ders_notu_yap`. Üçü ayrıdır çünkü
her birini tek başına isteyebilirsin ve her birinin uygulamasını
değiştirebilirsin.

Bu üçünü sırayla çalıştırmak bir Node'un işi değildir — onu Dispatcher
yapar, her istekte yeniden planlayarak.

---

## 13. Kontrol Listesi

- [ ] Dosya `nodes/<ad>.py`, içinde tek Node sınıfı, `ad` dosya adıyla aynı
- [ ] Ad ne yaptığını söylüyor, hangi kütüphaneyi kullandığını değil
- [ ] Node **tek** bir iş yapıyor
- [ ] `tetik_ifadesi` tek cümle, 160 karakterin altında, ayırt edici
- [ ] `agirlik` işin gerçek karmaşıklığına göre
- [ ] `gerekce` somut, en az 3 kelime, ne yaptığını söylüyor
- [ ] `parametreler` eksiksiz ve açıklamalı, anahtar/değer metin
- [ ] `calistir` her yoldan `str` döndürüyor
- [ ] Hatalar `NodeHatasi` ile bildiriliyor, yutulmuyor
- [ ] Başka Node ya da gövde iç modülü import edilmemiş
- [ ] Model yalnızca `baglam.modele_sor` ile çağrılıyor
- [ ] Uzun çıktı kırpılıyor
- [ ] `print()` / `input()` yok

---

## 14. Sohbete Yapıştırırken

Bu dosyanın altına şunu yazman yeterli:

> Yukarıdaki kurallara birebir uyan bir Node yaz.
> İstediğim: **<ne yapacağını buraya yaz>**
> Yalnızca Python kaynak kodu döndür, açıklama yazma.
