"""
Yetenek Kontrolü — "bu Node çalışabilecek mi?"
------------------------------------------------
Denetim bulgusu S-01: süreç Node'un ne yapacağını uzun uzun düşünüyor
ama YAPABİLECEK DURUMDA OLUP OLMADIĞINI hiç sormuyordu. Sonuç: kusursuz
denetimden geçmiş, künyeli, menülü bir Node yazılıyor ve ilk çalışmada
`ModuleNotFoundError` veriyor — üç ağır model çağrısı harcandıktan sonra.

Bu yüzden bağımlılık kontrolü YAZIMDAN ÖNCE yapılır. Eksik varsa iki yol:
kurulum talimatı verilip durulur, ya da kurulu olan bir alternatife
dönülür.

Kontrol AYRI BİR SÜREÇTE yapılır. `find_spec` çoğu durumda modül kodunu
çalıştırmaz ama paket `__init__` dosyaları için garantisi yoktur; bir
bağımlılık kontrolünün gövdeyi çökertmesi kabul edilemez.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Dict, List

logger = logging.getLogger("govde")

ZAMAN_ASIMI = 15

# Sözleşme modülleri: şablon zaten import eder, kontrol edilmez.
SOZLESME_MODULLERI = {"core", "core.node"}

_KOSUCU = r"""
import importlib.util, json, sys
sonuc = {}
for ad in json.loads(sys.argv[1]):
    try:
        sonuc[ad] = importlib.util.find_spec(ad) is not None
    except Exception:
        sonuc[ad] = False
print(json.dumps(sonuc))
"""


@dataclass
class YetenekRaporu:
    var: List[str] = field(default_factory=list)
    yok: List[str] = field(default_factory=list)
    kontrol_edilemedi: List[str] = field(default_factory=list)

    @property
    def eksiksiz(self) -> bool:
        return not self.yok

    def kurulum_onerisi(self) -> str:
        if not self.yok:
            return ""
        return "pip install " + " ".join(sorted(self.yok))


def kontrol(modul_adlari) -> YetenekRaporu:
    """Verilen modüllerin bu makinede bulunup bulunmadığını söyler."""
    adlar = sorted(
        {
            str(a).strip()
            for a in (modul_adlari or [])
            if isinstance(a, str) and a.strip() and a.strip() not in SOZLESME_MODULLERI
        }
    )
    rapor = YetenekRaporu()
    if not adlar:
        return rapor

    try:
        sonuc = subprocess.run(
            [sys.executable, "-c", _KOSUCU, json.dumps(adlar)],
            capture_output=True,
            text=True,
            timeout=ZAMAN_ASIMI,
        )
        veri: Dict[str, bool] = json.loads(sonuc.stdout or "{}")
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        logger.warning("Yetenek kontrolü yapılamadı: %s", exc)
        rapor.kontrol_edilemedi = adlar
        return rapor

    for ad in adlar:
        if ad not in veri:
            rapor.kontrol_edilemedi.append(ad)
        elif veri[ad]:
            rapor.var.append(ad)
        else:
            rapor.yok.append(ad)
    return rapor
