"""
Parametre Tanımı — Node'un neye ihtiyacı olduğunu söylediği yer
-----------------------------------------------------------------
`parametreler` iki biçimde yazılabilir. İkisi de geçerlidir:

    # Kısa biçim — her şey metin kutusu
    parametreler = {"metin": "özetlenecek metin"}

    # Uzun biçim — arayüzün doğru alanı çizebilmesi için
    parametreler = {
        "resim": {"aciklama": "işlenecek resim", "tur": "dosya"},
        "boyut": {"aciklama": "kenar uzunluğu", "tur": "sayi",
                  "varsayilan": "512"},
        "kip":   {"aciklama": "çıktı kipi", "tur": "secim",
                  "secenekler": ["hızlı", "kaliteli"]},
        "not":   {"aciklama": "ek not", "zorunlu": False},
    }

Kısa biçim bilerek korundu: var olan Node'lar bozulmasın ve basit bir
Node yazmak basit kalsın. Tür yazmayan her parametre metin sayılır.

Tür yalnızca ARAYÜZÜ ilgilendirir. Node'a her zaman metin gelir
(`girdi.parametre("boyut")` bir string döner) — tür bilgisi, kullanıcıya
doğru alanı göstermek içindir, Node'un içinde bir dönüşüm garantisi
değildir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

METIN = "metin"
UZUN_METIN = "uzunmetin"
DOSYA = "dosya"
SAYI = "sayi"
SECIM = "secim"

TURLER = (METIN, UZUN_METIN, DOSYA, SAYI, SECIM)


@dataclass
class Parametre:
    ad: str
    aciklama: str = ""
    tur: str = METIN
    secenekler: List[str] = field(default_factory=list)
    zorunlu: bool = True
    varsayilan: str = ""

    def sozluk(self) -> dict:
        return {
            "ad": self.ad,
            "aciklama": self.aciklama,
            "tur": self.tur,
            "secenekler": list(self.secenekler),
            "zorunlu": self.zorunlu,
            "varsayilan": self.varsayilan,
        }


def coz(parametreler: Any) -> List[Parametre]:
    """
    `parametreler` sözlüğünü Parametre listesine çevirir.
    Geçersiz girdide hata fırlatmaz — denetim `denetle()` işidir.
    """
    if not isinstance(parametreler, dict):
        return []

    sonuc: List[Parametre] = []
    for ad, deger in parametreler.items():
        if not isinstance(ad, str):
            continue
        if isinstance(deger, str):
            sonuc.append(Parametre(ad=ad, aciklama=deger))
            continue
        if not isinstance(deger, dict):
            continue
        tur = str(deger.get("tur", METIN)).strip().lower()
        secenekler = deger.get("secenekler") or []
        sonuc.append(
            Parametre(
                ad=ad,
                aciklama=str(deger.get("aciklama", "")),
                tur=tur if tur in TURLER else METIN,
                secenekler=[str(s) for s in secenekler]
                if isinstance(secenekler, list)
                else [],
                zorunlu=bool(deger.get("zorunlu", True)),
                varsayilan=str(deger.get("varsayilan", "")),
            )
        )
    return sonuc


def denetle(parametreler: Any) -> List[str]:
    """Sorunları döner. Boş liste = geçerli."""
    if parametreler is None:
        return []
    if not isinstance(parametreler, dict):
        return ["parametreler bir {ad: açıklama} sözlüğü olmalı"]

    sorunlar: List[str] = []
    for ad, deger in parametreler.items():
        if not isinstance(ad, str) or not ad:
            sorunlar.append("parametre adı metin olmalı")
            continue

        if isinstance(deger, str):
            continue  # kısa biçim, her zaman geçerli

        if not isinstance(deger, dict):
            sorunlar.append(
                f"'{ad}' parametresi ya açıklama metni ya da bir sözlük olmalı"
            )
            continue

        tur = str(deger.get("tur", METIN)).strip().lower()
        if tur not in TURLER:
            sorunlar.append(
                f"'{ad}' parametresinin türü '{tur}' geçersiz — "
                f"{', '.join(TURLER)} olabilir"
            )
        if tur == SECIM:
            secenekler = deger.get("secenekler")
            if not isinstance(secenekler, list) or not secenekler:
                sorunlar.append(
                    f"'{ad}' bir seçim parametresi ama 'secenekler' listesi yok"
                )
        if "aciklama" in deger and not isinstance(deger["aciklama"], str):
            sorunlar.append(f"'{ad}' parametresinin açıklaması metin olmalı")
    return sorunlar


def sozluk_listesi(parametreler: Any) -> List[Dict[str, Any]]:
    """Arayüzün form çizmek için kullandığı biçim."""
    return [p.sozluk() for p in coz(parametreler)]


# --------------------------------------------------------------------- #
# Menü (S-06): tek metin ya da liste
# --------------------------------------------------------------------- #

MENULER = ("Programcı", "Ressam", "Yazar", "Araçlar")


def menuleri_coz(deger) -> List[str]:
    """`menu` alanını normalleştirir. Boşsa boş liste (menüde görünmez)."""
    if not deger:
        return []
    if isinstance(deger, str):
        deger = [deger]
    if not isinstance(deger, (list, tuple)):
        return []
    return [str(m).strip() for m in deger if str(m).strip()]


def menuleri_denetle(deger) -> List[str]:
    """
    Menü adları KAPALI LİSTEDEN seçilir. Serbest bırakılsaydı her yeni
    Node kendine menü açar ve menü çöplüğe dönerdi. Yeni bir meslek
    eklemek ayrı ve bilinçli bir karar olmalıdır.
    """
    if deger and not isinstance(deger, (str, list, tuple)):
        return ["menu bir metin ya da metin listesi olmalı"]
    sonuc = []
    for ad in menuleri_coz(deger):
        if ad not in MENULER:
            sonuc.append(
                f"'{ad}' menüsü yok — seçenekler: {', '.join(MENULER)}"
            )
    return sonuc
