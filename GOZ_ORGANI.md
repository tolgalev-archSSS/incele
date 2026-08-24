# Göz Organı — Somut Yazım Kılavuzu

> **Bu dosyayı `ORGAN_YAZMA.md` ile BİRLİKTE bir sohbete yapıştır**
> (ikisi de gerekli — bu dosya genel organ kurallarını tekrar
> anlatmıyor, üstüne kuruyor). Altına başka bir şey yazmana gerek yok,
> aşağıdaki istek zaten net.

---

## 0. Karar — RF-DETR Nano

**Kullanılacak model: RF-DETR, `RFDETRNano` sınıfı, `rfdetr` paketi.**
Başka bir aday değerlendirilmeyecek, aşağıdaki kod bunu kullanacak.
Gerekçe kısaca:

- Ağustos 2026 itibarıyla açık kaynak, gerçek-zamanlı nesne tanımada
  COCO'da ilk kez 60+ AP'yi geçen model — hız/doğruluk dengesi en iyisi.
- **Apache 2.0** lisanslı (bkz. lisans notu aşağıda).
- Nano boyutu GPU'da 2.3 ms, CPU'da da kullanılabilir hızda — bu
  organ için "hızlı yeter, en yüksek doğruluk gerekmiyor" önceliğine
  uyuyor. Doğruluk yetmezse tek satır değişir: `RFDETRSmall`.

*(Karşılaştırma ayrıntısı ve elenen adaylar aşağıda, yalnızca
gerekçeyi görmek isteyenler için — karar yukarıdaki, değişmiyor.)*

<details>
<summary>Değerlendirilen adaylar (Ağustos 2026, web aramasıyla doğrulandı)</summary>

| Aday | Hız | Doğruluk | Lisans | Neden elenmedi/elendi |
|---|---|---|---|---|
| **RF-DETR** | Nano/Small: GPU'da 2.3-3.5 ms | COCO'da gerçek-zamanlı ilk 60+ AP | Apache 2.0 | **Seçildi** |
| YOLO11 / YOLO26 | Benzer, bazı boyutlarda daha hızlı | Yakın | AGPL-3.0 | Hız farkı küçük, RF-DETR'in lisansı daha az şart taşıyor — bkz. lisans notu |
| YOLOP | Gerçek zamanlı (Jetson TX2, 23 FPS) | Yol/şerit/araç için özel eğitilmiş | Açık kaynak | Genel amaçlı değil, farklı bir iş (bkz. Bölüm 6) |

RF-DETR, DINOv2 omurgalı bir transformer, Roboflow tarafından
geliştirildi, 8.6k GitHub yıldızı, aktif bakımda.

</details>

**Lisans notu:** Gövde kişisel makinede çalışıyor, dağıtılmıyor —
AGPL'in "kaynağı aç" yükümlülüğü dağıtım/ağ üzerinden sunma anında
devreye girer, kendi makinende kullanmak bunu tetiklemez; yani YOLO
seçilse de hukuki bir engel olmazdı. RF-DETR yine de tercih edildi
çünkü eşit hızda, Apache 2.0 daha az şart taşıyor ve Gövde'nin geri
kalanının duruşuyla tutarlı — gerekçe rahatlık, zorunluluk değil.

---

## 1. Kapsam — Bu Organ NE YAPAR, NE YAPMAZ

**Yapar:** ekranı (ya da bir kameradan gelen görüntüyü) periyodik olarak
izler, RF-DETR ile ne gördüğünü **yerel ve ucuz** biçimde tanır, yalnızca
gördüğü şey **değiştiğinde** gövdeye haber verir.

**Yapmaz:** hiçbir şeyi kontrol etmez, tuşa basmaz, fareyi oynatmaz,
oyun karakterini yönlendirmez, araba sürmez. **Yalnızca gözlemler ve
rapor eder.** Yönlendirme/kontrol ayrı bir iştir — bu organın
`gonder()` ile bildirdiği bilgiyi okuyup bir Node/Plugin karar
verir ve eyleme geçer (bkz. Bölüm 6, "Sonraki Adım").

Sebep: "bir organ bir şey yapar" ilkesi (bkz. `ORGAN_YAZMA.md` Bölüm 0).
Gözlem ile eylemi aynı dosyada karıştırmak, hem test etmeyi hem de
güvenliği zorlaştırır — özellikle eylem bir aracı/oyunu yönlendirecekse.

---

## 2. Kurulum Gereksinimleri

```bash
pip install rfdetr mss
```

- **Python ≥ 3.10** (Gövde zaten bunu şart koşuyor, `GOVDE.md` §Kurulum).
- `mss` — ekran görüntüsü almak için, hızlı ve platform bağımsız.
- İlk çalıştırmada RF-DETR ağırlıkları internetten iner (birkaç yüz MB),
  sonra yerelde önbelleğe alınır — **ilk açılışta internet gerekir.**
- **GPU notu:** RF-DETR PyTorch üzerinde çalışır. Gövdenin ölçüm
  yaptığı kutu AMD RX 9070 XT (kararlar.md Bölüm 45) — PyTorch'un
  varsayılan pip paketi CUDA'ya göre gelir, ROCm için ayrı bir indeksten
  kurulması gerekebilir (`pip install torch --index-url
  https://download.pytorch.org/whl/rocm6.x`, sürüm numarasını kontrol
  et). Kurulmazsa RF-DETR otomatik CPU'ya düşer — Nano boyutu CPU'da da
  kullanılabilir hızda çalışır, yalnızca GPU kadar hızlı olmaz.

---

## 3. Davranış Sözleşmesi — Maliyeti Ucuz Tutan Kısım

`ORGAN_YAZMA.md` Bölüm 3.3'ün gereği: `gonder()` her çağrıldığında bir
model turu başlıyor. Bu organ şöyle çalışmalı:

1. Her `TARAMA_ARALIGI` saniyede bir (varsayılan **2.0 sn**) ekran
   görüntüsü al.
2. RF-DETR ile tanı — bu adım **modele hiç uğramaz**, tamamen yerel.
3. Tanınan nesneleri `{sınıf_adı: adet}` sözlüğüne indir (örn.
   `{"person": 1, "car": 2}`).
4. Bunu **son bildirilen durumla karşılaştır.** Aynıysa hiçbir şey
   yapma, döngüye devam et.
5. Farklıysa (yeni bir sınıf çıktı, biri kayboldu, adet değişti) —
   **ancak o zaman** `gonder()` çağır, insan-okur bir Türkçe cümleyle:
   *"Ekranda şunlar görünüyor: 1 kişi, 2 araba."*
6. Son bildirilen durumu güncelle.

Bu, mikrofon organının VAD'ı ve pano izleyicinin `metin != son_metin`
kontrolüyle birebir aynı disiplin — yalnızca burada "değişiklik" ses
değil, nesne kümesi.

**Güven eşiği:** RF-DETR'nin `predict(..., threshold=0.5)` parametresini
kullan (varsayılan) — düşürme, aksi halde titrek/gürültülü algılama
sürekli sahte sinyal üretir ve kuyruğu doldurur.

---

## 4. İskelet — Tam Örnek

```python
"""
Göz — ekranı RF-DETR ile izler, görünen nesne kümesi değiştiğinde
gövdeye haber verir. Yalnızca gözlemler; hiçbir eylemde bulunmaz.

Bağımlılık: pip install rfdetr mss
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Dict, Optional

from core.girdi import GirdiOrgani

TARAMA_ARALIGI = 2.0     # saniye
GUVEN_ESIGI = 0.5
MODEL_BOYUTU = "nano"    # "nano" | "small" | "medium" | "large"


class Eksik(Exception):
    """Gereken bir kütüphane kurulu değil."""


def _bagimliliklari_yukle():
    """İçe aktarma çalışma anına bırakılır (bkz. ORGAN_YAZMA.md Bölüm 3.2)."""
    try:
        import mss
        from rfdetr import RFDETRNano, RFDETRSmall
        from rfdetr.assets.coco_classes import COCO_CLASSES
    except ImportError as exc:
        raise Eksik(
            "göz için 'rfdetr' ve 'mss' gerekli (pip install rfdetr mss)"
        ) from exc
    sinif = {"nano": RFDETRNano, "small": RFDETRSmall}.get(MODEL_BOYUTU, RFDETRNano)
    return mss, sinif, COCO_CLASSES


class Goz(GirdiOrgani):
    ad = "goz"

    def __init__(self):
        self._calisiyor = False
        self._thread: Optional[threading.Thread] = None
        self._son_durum: Dict[str, int] = {}

    @staticmethod
    def bagimliliklari_dene() -> None:
        """Eksik varsa Eksik fırlatır. `/organ` bunu sorup gösterir."""
        _bagimliliklari_yukle()

    def baslat(self, gonder: Callable[[str], None]) -> None:
        # Yalnızca içe aktarmayı burada dene (hızlı, hemen döner).
        # Modelin kendisi AĞIR yüklenir — o yüzden thread'in İÇİNE
        # bırakılıyor, baslat() bloklamasın diye.
        _bagimliliklari_yukle()
        self._calisiyor = True
        self._thread = threading.Thread(
            target=self._dongu, args=(gonder,), name="goz", daemon=True,
        )
        self._thread.start()

    def durdur(self) -> None:
        self._calisiyor = False

    def _dongu(self, gonder: Callable[[str], None]) -> None:
        mss, ModelSinifi, COCO_CLASSES = _bagimliliklari_yukle()
        model = ModelSinifi()          # ağır adım — burada, thread içinde

        with mss.mss() as sct:
            while self._calisiyor:
                try:
                    kare = sct.grab(sct.monitors[1])  # birincil ekran
                    durum = self._tani(model, kare, COCO_CLASSES)
                    if durum != self._son_durum and durum:
                        self._son_durum = durum
                        gonder(f"Ekranda şunlar görünüyor: {self._ozetle(durum)}.")
                    elif not durum and self._son_durum:
                        self._son_durum = {}
                        gonder("Ekranda artık tanınan bir nesne yok.")
                except Exception:
                    pass  # tek karedeki hata döngüyü durdurmasın
                time.sleep(TARAMA_ARALIGI)

    @staticmethod
    def _tani(model, kare, COCO_CLASSES) -> Dict[str, int]:
        import numpy as np
        from PIL import Image

        goruntu = Image.frombuffer(
            "RGB", kare.size, kare.rgb, "raw", "RGB", 0, 1
        )
        sonuc = model.predict(goruntu, threshold=GUVEN_ESIGI)
        durum: Dict[str, int] = {}
        for sinif_id in sonuc.class_id:
            ad = COCO_CLASSES[int(sinif_id)]
            durum[ad] = durum.get(ad, 0) + 1
        return durum

    @staticmethod
    def _ozetle(durum: Dict[str, int]) -> str:
        return ", ".join(f"{adet} {ad}" for ad, adet in durum.items())
```

---

## 5. Neden Bu Şekilde — Kısa Gerekçeler

- **Model yükleme `_dongu` içinde, `baslat()` içinde değil** —
  `ORGAN_YAZMA.md` Bölüm 3.1'in "hemen dön" kuralı. RF-DETR'nin ilk
  yüklenmesi saniyeler sürebilir; bu, `baslat()`'ı bloklarsa girdi
  kapısının açılışı kilitlenir.
- **`_tani` bir istisna yerse döngü durmaz** (`except Exception: pass`)
  — tek bozuk kare (ör. ekran değişirken yakalanan yarım görüntü)
  organı öldürmemeli. Bu, `ORGAN_YAZMA.md`'nin genel "bozuk parça
  gövdeyi düşürmez" ilkesinin bu organa özel uygulanışı.
- **`nano` varsayılan, `small`/`medium` değil** — en hızlı seçenek.
  Doğruluk yetmezse `MODEL_BOYUTU` sabitini değiştir, kod aynı kalır.

---

## 6. Sonraki Adım (Bu Kılavuzun Kapsamı Dışında)

Bu organ yalnızca **gözlemler**. Sıradaki iki iş ayrı, bilerek burada
yazılmadı:

1. **Eylem:** "gördüğüne göre bir şey yap" (oyun karakterini yönlendir,
   klavyeye bas) — bu bir **Node**'dur, bu organ değil. Node,
   `girdi.metin`'den (bu organın `gonder()` ile ilettiği cümleden)
   ne yapması gerektiğini çıkarır. `NODE_YAZMA.md`'yi kullan.
2. **Yol/şerit takibi (araba örneği):** genel nesne tanıma (RF-DETR)
   bunun için doğru araç değil — **YOLOP** (`hustvl/YOLOP`,
   `torch.hub.load('hustvl/yolop', 'yolop', pretrained=True)`) yol
   alanı + şerit + araç tanımayı tek seferde, gerçek zamanlı yapan,
   bu iş için özel eğitilmiş açık kaynak bir model. İstersen bunun
   için ayrı bir kılavuz da hazırlarım — farklı bir model, farklı bir
   organ (`ad = "yol_gozu"` gibi), bu dosyanın deseniyle aynı iskelet.

---

## 7. Teslim

```
organlar/goz.py
```

Kullanıcıya söylenecek: *"Önce `pip install rfdetr mss` çalıştır
(ilk çalıştırmada model ağırlıkları için internet gerekir). Dosyayı
`organlar/` klasörüne koy, gövdeyi yeniden başlat, `/organ goz ac`
ile aç."*
