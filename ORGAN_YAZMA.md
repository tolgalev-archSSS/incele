# Organ Yazma Kılavuzu

> **Bu dosyayı olduğu gibi bir sohbete yapıştır, altına ne istediğini
> yaz.** Tek başına yeter.
>
> Örnek kullanım: *"Panodaki metin değiştiğinde bunu gövdeye haber
> veren bir organ istiyorum."* — bu metnin altına yapıştırılır.

---

## 0. Önce Bunu Oku — İki Tür Organ Var, Karıştırma

**Organ tanımı:** dışarıdan bir sinyal alıp gövdeye ileten parça.
Kendi başına bir iş bitirmez, karar vermez — sadece algılar ve aktarır.

|  | Sorulunca bakan organ | Sürekli dinleyen organ |
|---|---|---|
| Örnek | "ekranda ne var?" | panoyu izleyen, mikrofon |
| Ne zaman çalışır | kullanıcı mesaj gönderince | kendiliğinden, her an |
| Nereye bağlanır | **slot** (`core/slot.py`) | **girdi kapısı** (`core/girdi.py`) |
| Otomatik keşif var mı | **HAYIR** — elle bağlanır | **EVET** — `organlar/` klasörüne at, gövde açılışta bulur |
| Bu kılavuzun odağı | Bölüm 6 (ikincil) | Bölüm 1-4 (ana konu) |

Sebep: sürekli çalışan bir iş istek yoluna (slot) konursa, kullanıcı
mesaj yazarken organı beklemek zorunda kalır. Kasma organ sayısından
değil, işi yanlış kapıya koymaktan gelir.

**Neredeyse her istek "sürekli dinleyen organ"dır.** "Panoyu izle",
"belirli bir pencere açılınca haber ver", "klasörü izle" — hepsi bu.
"Sorulunca bakan organ" yalnızca kullanıcı bir şey SORDUĞUNDA devreye
girecek, arka planda hiç çalışmayan bir bilgi kaynağıysa gerekir (Bölüm
5'e bak). Emin değilsen, sürekli dinleyen organ yaz.

---

## 1. Sürekli Dinleyen Organ — Sözleşme

```python
from core.girdi import GirdiOrgani

class PanoIzleyici(GirdiOrgani):
    ad = "pano_izleyici"          # dosya adıyla aynı olmalı

    def baslat(self, gonder):
        """
        BLOKLAMAZ — kendi thread'ini açar, hemen döner. Burada bir
        `while` döngüsü YAZMA; thread'in içine yaz.
        """
        ...

    def durdur(self):
        """Kapanışta çağrılır. Sessizce ve hızlı dönmeli."""
        ...
```

`gonder(metin: str)` — sinyal gördüğünde bunu çağır. Bu, gövdenin
girdi kuyruğuna bir mesaj bırakır ve **yeni bir tur başlatır**, tıpkı
kullanıcı o metni yazmış gibi. Dispatcher normal yoldan devreye girer.

---

## 2. İskelet — Tam Örnek

```python
"""Pano İzleyici — panodaki metin değişince gövdeye haber verir."""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional

from core.girdi import GirdiOrgani

KONTROL_ARALIGI = 1.0   # saniye — ne kadar sık kontrol edilecek


class Eksik(Exception):
    """Gereken bir kütüphane kurulu değil."""


def _bagimliliklari_yukle():
    """İçe aktarma çalışma anına bırakılır (bkz. Bölüm 3)."""
    try:
        import pyperclip
    except ImportError as exc:
        raise Eksik(
            "pano izlemek için 'pyperclip' gerekli (pip install pyperclip)"
        ) from exc
    return pyperclip


class PanoIzleyici(GirdiOrgani):
    ad = "pano_izleyici"

    def __init__(self):
        self._calisiyor = False
        self._thread: Optional[threading.Thread] = None
        self._son_metin = ""

    @staticmethod
    def bagimliliklari_dene() -> None:
        """Eksik varsa Eksik fırlatır. `/organ` bunu sorup gösterir."""
        _bagimliliklari_yukle()

    def baslat(self, gonder: Callable[[str], None]) -> None:
        pyperclip = _bagimliliklari_yukle()   # eksikse burada patlar,
                                               # girdi kapısı yakalar
        self._calisiyor = True
        self._thread = threading.Thread(
            target=self._dongu, args=(gonder, pyperclip),
            name="pano-izleyici", daemon=True,
        )
        self._thread.start()

    def durdur(self) -> None:
        self._calisiyor = False

    def _dongu(self, gonder, pyperclip) -> None:
        while self._calisiyor:
            try:
                metin = pyperclip.paste()
            except Exception:
                metin = ""
            if metin and metin != self._son_metin:
                self._son_metin = metin
                gonder(f"panoya kopyalandı: {metin}")
            time.sleep(KONTROL_ARALIGI)
```

---

## 3. Üç Kural — Bunlara Aykırı Organ Yazma

### 3.1 Bloklama, Kendi Thread'ini Aç

`baslat()` HEMEN dönmeli. İçinde `while True` varsa, o döngü mutlaka
bir `threading.Thread(..., daemon=True)` içinde olmalı. `baslat()`'ın
kendisi bloklarsa girdi kapısının başlatma sırası kilitlenir, diğer
organlar hiç başlamaz.

### 3.2 Üçüncü Taraf Kütüphane — Lazy Import Zorunlu

`pyperclip`, `watchdog`, `pynput` gibi bir kütüphane gerekiyorsa
dosyanın **tepesinde import etme** — `organlar/` klasörü açılışta
taranır, tepedeki bir `import` patlarsa organın **tamamı** reddedilir.
İçe aktarmayı `baslat()`'ın (ya da ayrı bir yardımcı fonksiyonun)
içine bırak, `ImportError`'ı yakalayıp `Eksik` gibi anlamlı bir
istisnaya çevir ve `pip install ...` komutunu mesaja yaz. Yukarıdaki
iskelet (`_bagimliliklari_yukle`) bunun deseni — `core/organlar/mikrofon.py`
zaten aynı deseni kullanıyor, birebir kopyalayabilirsin.

`bagimliliklari_dene()` opsiyonel ama önerilir: `/organ` komutu bunu
çağırıp "açık ama şu an çalışamıyor, şu paket eksik" diye söyleyebiliyor
— yoksa yalnızca `baslat()` başarısız olduğunda (organ açılışta gövdeyi
düşürmeden loglanarak) anlaşılır.

**Lisans notu:** Gövde kişisel makinede çalışıyor, dağıtılmıyor.
AGPL/GPL gibi copyleft lisansların "kaynağı aç" yükümlülüğü dağıtım ya
da ağ üzerinden başkasına sunma anında devreye girer — yerel kullanım
bunu tetiklemez. Eşit iki seçenekte permissive (MIT/Apache/BSD) olanı
tercih et, ama AGPL/GPL bir engel değil; yalnızca proje bir gün
paylaşılırsa/dağıtılırsa fark yaratır.

### 3.3 Sinyal Ucuz Olmalı, Model Çağrısı DEĞİL

Bu en kritik kural. `gonder()` her çağrıldığında bir "tur" başlar ve
bu, Dispatcher'ı (çoğu zaman modeli) tetikler. Organ saniyede bir
`gonder()` çağırırsa, kullanıcının gerçek mesajları bu turların
arkasında kuyrukta bekler ve her boş kontrol bir model çağrısına
dönüşebilir.

Mikrofon organı bunu şöyle çözüyor: ses seviyesini yerel olarak (VAD)
ölçüyor, modele hiç uğramadan "bu gerçek bir konuşma mı" diye
filtreliyor, `gonder()`'ı yalnızca gerçek bir konuşma bittiğinde
çağırıyor. Kendi organını yazarken aynı disiplin: **algılama yerel ve
ucuz olsun (dosya sistemi olayı, panonun değişmesi, bir eşiğin
aşılması), yalnızca gerçek bir olayda `gonder()` çağrılsın.**

Yukarıdaki örnekte bu, `metin != self._son_metin` kontrolüyle
sağlanıyor — pano her okunduğunda değil, gerçekten DEĞİŞTİĞİNDE
`gonder()` çağrılıyor.

---

## 4. Otomatik Keşif — Neden "Atınca Görünür"

Gövde açılışta `organlar/` klasörünü tarar (`core/parca_defteri.py`,
`bootstrap.py`). Bir dosyanın **kaydedilmesi** için:

1. Doğrudan `organlar/` içinde olmalı (alt klasör değil), adı `_` ile
   başlamamalı.
2. İçinde `core.girdi.GirdiOrgani`'den türeyen, **o dosyada tanımlı**
   bir sınıf olmalı.
3. `ad` alanı dolu ve `^[\w\-]{1,64}$` desenine uymalı.
4. `baslat()` gerçekten override edilmiş olmalı.

Bunlardan biri eksikse dosya **tamamen reddedilir**, gövde düşmez —
sebebiyle birlikte loglanır. Bu yüzden Bölüm 3.2'deki lazy-import
kuralı hayati: dosyanın tepesindeki bir `import` patlarsa, dosyanın
tamamı adım 2'ye bile gelmeden reddedilir.

---

## 5. Açma/Kapama

Organlar **varsayılan olarak kapalıdır** — bu bilinçli bir karar,
sürekli dinlemek (özellikle mikrofon gibi) gövdeye verilen en mahrem
yetkidir. Açmak için:

```
/organ pano_izleyici ac
```

`/organ <ad> ac` hem gövdeyle gelen (mikrofon gibi) hem `organlar/`
klasöründen taranan (dışarıda yazılmış) organları tanır — ikisi de
`/organ` (argümansız) ile listelenir, ikisi de bu komutla açılıp
kapatılabilir (Bölüm 67). Bağımlılığı eksikse ("açıldı ama şu an
çalışamaz: ...") ne eksik olduğunu söyler; sessizce "açıldı" demez.

---

## 6. Sorulunca Bakan Organ (SlotHandler) — İkincil Yol

Bunu yalnızca gerçekten "kullanıcı sorduğunda bak, arka planda hiç
çalışma" istiyorsan kullan (bkz. Bölüm 0 tablosu).

```python
from core.slot import SlotHandler, SlotContext

class EkranOrgani(SlotHandler):
    name = "ekran"

    def before_model(self, ctx: SlotContext):
        goruntu = ekrani_oku()                # kendi işin, senkron
        ctx.extra_context.append(f"[Ekran] {goruntu}")
        return None      # None = akış modele devam etsin
```

| Alan / metot | Ne işe yarar |
|---|---|
| `ctx.user_input` | Kullanıcının o turda yazdığı ham metin. |
| `ctx.messages` | O ana kadarki sohbet geçmişi. |
| `ctx.extra_context.append(metin)` | Modele gitmeden önce sistem mesajı olarak eklenir — bilgi sağlamanın yolu budur. |
| `before_model(ctx) -> Optional[str]` | `None` dönersen akış modele devam eder (yukarıdaki gibi, bilgi ekleyip geç). Bir `str` dönersen **model hiç çağrılmaz**, döndürdüğün metin doğrudan cevap olur — yalnızca işi tek başına bitirebiliyorsan kullan. |
| `after_model(ctx, reply) -> str` | Modelin cevabını görüp değiştirmek istersen ez; varsayılan dokunmadan geri verir. Birden fazla handler varsa ters sırayla zincirlenir. |

**ÖNEMLİ — burada otomatik keşif YOK.** `organlar/` klasörüne atman
yetmez, hiçbir şey olmaz. Bu tür, `Node`/`Plugin`/`GirdiOrgani`'nin
aksine bir klasör taraması ile değil, **elle** bağlanıyor:

```python
# bootstrap.py içinde, pipeline kurulduktan sonra:
pipeline.register_slot_handler(EkranOrgani())
```

Yani dışarıda yazılan bu tür bir organ dosyası tek başına yeterli
değildir — devreye girmesi için `bootstrap.py`'ye bu satırın da elle
eklenmesi gerekir. Bunu istersen ayrıca söyle, o satırı da hazırlarım.

---

## 7. Teslim

```
organlar/<ad>.py        # ad alanıyla dosya adı birebir aynı
```

Dosyanın başına, ne yaptığını ve varsa üçüncü taraf bağımlılığını bir
yorum satırı olarak yaz:

```python
"""<Ad> — <ne yaptığı>. Bağımlılık: pip install <paket>."""
```

**Alternatif teslim yolu (Bölüm 65):** organ mı Node mu Plugin mi
olduğundan emin değilsen (ya da tek bir kabul noktası istiyorsan)
`kabul/` klasörüne koy. Gövde açılışta (ya da `/kabul` komutuyla
anında) dosyayı **hiç çalıştırmadan**, yalnızca AST üzerinden okuyup
türünü kendisi bulur, `baslat()`'ın tanımlı olup olmadığı gibi bu
kılavuzdaki kuralları denetler, geçerliyse `organlar/` içine kendisi
taşır. Geçersizse dosya `kabul/` içinde kalır, sebebi görünür.

Teslim ederken kullanıcıya şunu söyle: *"Bu dosyayı `organlar/`
klasörüne (ya da türünden emin değilsen `kabul/` klasörüne) koy,
gövdeyi yeniden başlat, `/organ <ad> ac` ile aç."*
