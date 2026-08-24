"""
Kabul — Bölüm 65
------------------
Dışarıda (bu gövdenin dışında, örn. başka bir sohbette NODE_YAZMA.md /
PLUGIN_YAZMA.md / ORGAN_YAZMA.md ile) yazılmış bir dosyanın Node mu,
Plugin mi, yoksa Organ mı olduğunu OTOMATİK tespit eder, doğru
sözleşmeye göre STATİK (kod hiç çalıştırılmadan) denetler, geçerliyse
doğru klasöre taşır.

Neden ayrı bir klasör: `nodes/`, `pluginler/`, `organlar/` klasörleri
zaten "hangi tür olduğu bilinen" dosyaları tarıyor — kullanıcı bir
dosyayı hangi klasöre koyacağını önceden bilmek zorunda kalıyordu.
`kabul/` bunu ortadan kaldırır: dosyayı oraya at, sistem türünü
kendisi bulsun.

GÜVENLİK
--------
Tür tespiti ve alan denetimi tamamen AST üzerinden yapılır — kod
HİÇBİR ZAMAN import edilmez/çalıştırılmaz. `core/node_yazar.py`'nin
`statik_denetim`'iyle aynı disiplin, üç türe genelleştirilmiş hali.
Bir dosya geçersizse `kabul/` içinde kalır, sebebi kaydedilir —
sessizce silinmez, sessizce de kurulmaz.
"""

from __future__ import annotations

import ast
import logging
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .node_yazar import (
    Rapor,
    _alanlari_denetle as _node_alanlarini_denetle,
    _importlari_denetle,
    _sinif_alanlari,
)

logger = logging.getLogger("govde")

AD_DESENI = re.compile(r"^[\w\-]{1,64}$", re.UNICODE)

# Taban sınıf adı -> (tür anahtarı, hedef klasör adı, zorunlu metot)
TABAN_ESLEME: Dict[str, Tuple[str, str, str]] = {
    "Node": ("node", "nodes", "calistir"),
    "Plugin": ("plugin", "pluginler", "calistir"),
    "GirdiOrgani": ("organ", "organlar", "baslat"),
}

# tür anahtarı -> hedef klasör adı (çifte sözlük aramasını önlemek için ayrı)
TUR_HEDEF_KLASOR: Dict[str, str] = {
    tur: klasor for tur, klasor, _metot in TABAN_ESLEME.values()
}


@dataclass
class KabulSonucu:
    dosya: str = ""
    tur: Optional[str] = None          # "node" | "plugin" | "organ" | None
    tasindi_mi: bool = False
    hedef: str = ""
    sorunlar: List[str] = field(default_factory=list)
    # Plugin'in `arayuz_dosyasi` alanı doluysa, ana dosyayla BİRLİKTE
    # taşınması gereken yardımcı dosya adı (Bölüm 71).
    yardimci_dosya: Optional[str] = None

    @property
    def gecerli(self) -> bool:
        return not self.sorunlar


def _sinif_ve_tur_bul(agac: ast.Module) -> Tuple[Optional[ast.ClassDef], Optional[str]]:
    """İlk taban sınıf eşleşmesini döner — bir dosyada birden fazla
    türden sınıf beklenmiyor, karışıksa ilk eşleşen esas alınır."""
    for dugum in agac.body:
        if not isinstance(dugum, ast.ClassDef):
            continue
        for taban in dugum.bases:
            adi = taban.attr if isinstance(taban, ast.Attribute) else getattr(taban, "id", "")
            if adi in TABAN_ESLEME:
                return dugum, adi
    return None, None


def _metot_tanimli_mi(sinif: ast.ClassDef, ad: str) -> bool:
    return any(
        isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d.name == ad
        for d in sinif.body
    )


def _plugin_alanlarini_denetle(sinif: ast.ClassDef, alanlar: dict, sorunlar: List[str]) -> None:
    ad = alanlar.get("ad")
    if not isinstance(ad, str) or not AD_DESENI.match(ad or ""):
        sorunlar.append("ad geçersiz (harf, rakam, alt çizgi, tire)")
    baslik = alanlar.get("baslik")
    if not (isinstance(baslik, str) and baslik.strip()) and not (
        isinstance(ad, str) and ad.strip()
    ):
        sorunlar.append("ne 'baslik' ne 'ad' dolu")
    if not _metot_tanimli_mi(sinif, "calistir"):
        sorunlar.append("calistir() tanımlanmamış")


def _organ_alanlarini_denetle(sinif: ast.ClassDef, alanlar: dict, sorunlar: List[str]) -> None:
    ad = alanlar.get("ad")
    if not isinstance(ad, str) or not AD_DESENI.match(ad or ""):
        sorunlar.append("ad geçersiz (harf, rakam, alt çizgi, tire)")
    if not _metot_tanimli_mi(sinif, "baslat"):
        sorunlar.append("baslat() tanımlanmamış")


def denetle(yol: Path) -> KabulSonucu:
    """Bir dosyayı okur, türünü bulur, o türün sözleşmesine göre
    denetler. Kod ÇALIŞTIRILMAZ."""
    yol = Path(yol)
    sonuc = KabulSonucu(dosya=yol.name)

    try:
        kaynak = yol.read_text(encoding="utf-8")
    except OSError as exc:
        sonuc.sorunlar.append(f"dosya okunamadı: {exc}")
        return sonuc

    try:
        agac = ast.parse(kaynak)
    except SyntaxError as exc:
        sonuc.sorunlar.append(f"sözdizimi hatası (satır {exc.lineno}): {exc.msg}")
        return sonuc

    ithalat_raporu = Rapor(yol=yol)
    _importlari_denetle(agac, ithalat_raporu)
    sonuc.sorunlar.extend(ithalat_raporu.sorunlar)

    sinif, taban_adi = _sinif_ve_tur_bul(agac)
    if sinif is None:
        sonuc.sorunlar.append(
            "dosyada Node, Plugin ya da GirdiOrgani'den türeyen bir sınıf yok"
        )
        return sonuc

    tur, _hedef_klasor, _zorunlu_metot = TABAN_ESLEME[taban_adi]
    sonuc.tur = tur
    alanlar = _sinif_alanlari(sinif)

    if tur == "node":
        node_raporu = Rapor(yol=yol)
        node_raporu.ad = str(alanlar.get("ad") or "")
        node_raporu.tetik_ifadesi = str(alanlar.get("tetik_ifadesi") or "")
        _node_alanlarini_denetle(sinif, alanlar, node_raporu)
        sonuc.sorunlar.extend(node_raporu.sorunlar)
    elif tur == "plugin":
        _plugin_alanlarini_denetle(sinif, alanlar, sonuc.sorunlar)
        yardimci = alanlar.get("arayuz_dosyasi")
        if isinstance(yardimci, str) and yardimci.strip():
            sonuc.yardimci_dosya = yardimci.strip()
    elif tur == "organ":
        _organ_alanlarini_denetle(sinif, alanlar, sonuc.sorunlar)

    return sonuc


def tara_ve_yerlestir(kabul_dizini: Path, proje_kok: Path) -> List[KabulSonucu]:
    """
    `kabul_dizini`'ndeki her .py dosyasını denetler. Geçerliyse doğru
    klasöre TAŞIR (kopya değil — kabul/ geçici bir bekleme odası,
    kalıcı depo değil). Geçersizse dosya `kabul/` içinde kalır, sebebi
    döndürülen sonuçta durur; hiçbir şey sessizce silinmez.
    """
    kabul_dizini = Path(kabul_dizini)
    if not kabul_dizini.is_dir():
        return []

    sonuclar: List[KabulSonucu] = []
    for yol in sorted(kabul_dizini.glob("*.py")):
        if yol.name.startswith("_"):
            continue
        sonuc = denetle(yol)
        sonuclar.append(sonuc)

        if not sonuc.gecerli:
            logger.warning(
                "Kabul: '%s' reddedildi — %s", yol.name, "; ".join(sonuc.sorunlar)
            )
            continue

        hedef_klasor = TUR_HEDEF_KLASOR[sonuc.tur]
        hedef_dizin = proje_kok / hedef_klasor
        hedef_dizin.mkdir(parents=True, exist_ok=True)
        hedef_yol = hedef_dizin / yol.name

        if hedef_yol.exists():
            sonuc.sorunlar.append(f"hedefte aynı adda dosya zaten var: {hedef_yol}")
            logger.warning(
                "Kabul: '%s' taşınamadı — hedefte zaten var (%s)", yol.name, hedef_yol
            )
            continue

        shutil.move(str(yol), str(hedef_yol))
        sonuc.tasindi_mi = True
        sonuc.hedef = str(hedef_yol)
        logger.info(
            "Kabul: '%s' → %s olarak tanındı, %s içine taşındı.",
            yol.name, sonuc.tur, hedef_klasor,
        )

        # Bölüm 71 — Plugin'in `arayuz_dosyasi` alanı doluysa, o dosya
        # da BİRLİKTE taşınmalı; yoksa `plugin_arayuzu()` onu ana
        # dosyanın YENİ konumunda (pluginler/) arar ama dosya hâlâ
        # kabul/'de kalmış olur, "bulunamadı" hatası verir.
        if sonuc.yardimci_dosya:
            yardimci_kaynak = kabul_dizini / sonuc.yardimci_dosya
            if yardimci_kaynak.is_file():
                yardimci_hedef = hedef_dizin / sonuc.yardimci_dosya
                if yardimci_hedef.exists():
                    logger.warning(
                        "Kabul: '%s' yardımcı dosyası taşınamadı — hedefte "
                        "zaten var (%s)", sonuc.yardimci_dosya, yardimci_hedef,
                    )
                else:
                    shutil.move(str(yardimci_kaynak), str(yardimci_hedef))
                    logger.info(
                        "Kabul: yardımcı dosya da taşındı: %s", sonuc.yardimci_dosya
                    )
            else:
                # Engelleyici değil — plugin çalışır, yalnızca kendi
                # arayüzü olmadan (menüde normal form görünür).
                logger.warning(
                    "Kabul: '%s' plugin'i 'arayuz_dosyasi: %s' istiyor ama "
                    "kabul/ içinde böyle bir dosya yok.",
                    yol.name, sonuc.yardimci_dosya,
                )

    return sonuclar
