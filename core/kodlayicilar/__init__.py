"""
Kodlayıcılar — kod düzenlemeyi fiilen yapan uygulayıcılar
---------------------------------------------------------
"Aider kullanalım mı?" sorusunu geri dönülebilir hale getiren katman
budur. Kod yazma TEK bir Node'dur (`nodes/kod_yaz.py`); arkasındaki
uygulayıcı değiştirilebilir — tıpkı model motorlarının
`core/saglayicilar/` altında değiştirilebilmesi gibi (Bölüm 3).

  ici   : kendi minimal uygulayıcımız. Tek/az dosya, katı arama-değiştirme
          bloğu, olmazsa tam dosya yedeği. Bağımlılık yok.
  aider : Aider'ı tek seferlik (etkileşimsiz) çağıran sarmalayıcı.
          Repo haritası, git commit'leri ve düzenleme biçimi
          dayanıklılığı Aider'dan gelir. Aider kurulu olmalıdır.

Yeni uygulayıcı eklemek: bu klasöre bir dosya, `KAYIT`'a bir satır,
`config.yaml -> kod.kodlayici`. Node sözleşmesi değişmez.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Protocol


@dataclass
class KodIstegi:
    istek: str
    dosyalar: List[str]
    alan: "object"  # KodAlani — döngüsel import olmasın diye gevşek tip
    modele_sor: Callable[[str], str]


@dataclass
class KodSonucu:
    degisen: List[str] = field(default_factory=list)
    ozet: str = ""
    basarili: bool = True


class Kodlayici(Protocol):
    ad: str

    def duzenle(self, istek: KodIstegi) -> KodSonucu:
        """Değişikliği uygular. Hata durumunda KodAlaniHatasi/NodeHatasi fırlatır."""


def olustur(ad: str) -> Kodlayici:
    from ..error_handling import ConfigError
    from .aider import AiderKodlayici
    from .ici import IciKodlayici

    KAYIT: Dict[str, type] = {
        "ici": IciKodlayici,
        "aider": AiderKodlayici,
    }
    ad = (ad or "ici").strip().lower()
    if ad not in KAYIT:
        raise ConfigError(
            f"Bilinmeyen kodlayıcı: '{ad}'. Seçenekler: {', '.join(sorted(KAYIT))}"
        )
    return KAYIT[ad]()
