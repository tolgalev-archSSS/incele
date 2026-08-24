"""
Node Defteri — Node'ları bulur, denetler, aday eler
----------------------------------------------------
`nodes/` klasörü taranır, her dosya import edilir, `Node` alt sınıfları
kaydedilir. Bozuk bir Node gövdeyi DÜŞÜRMEZ: reddedilir, sebebi
kaydedilir, `/node` komutunda görünür. ("Node'um neden çalışmıyor"
sorusunun cevabı tek komutta bulunabilmelidir.)

DENETİM — iki ayrı sertlik:

  Nesnel kontroller (yanlış pozitifi yok) -> KAYIT EDİLMEZ
    ad, tetik_ifadesi, calistir eksikse; ağırlık geçersizse;
    gerekçe yoksa ya da bir iki kelimeden ibaretse.

  Sezgisel kontrol (yanılabilir) -> KAYIT EDİLİR, UYARILIR
    gerekçe "güvenli olsun" gibi soyutsa. Bu kontrol kelime listesine
    dayanır ve geçerli bir gerekçeyi yanlışlıkla yakalayabilir; sezgisel
    bir kontrolün Node'u sessizce devre dışı bırakması kabul edilemez.

Gerekçenin zorunlu olmasının sebebi ağırlık enflasyonudur: gerekçe
istenmezse herkes her şeyi ihtiyaten ağır işaretler ve ağırlık sistemi
anlamını yitirir. Göz ardı edilebilen bir uyarı çapa değildir.

ÖN ELEME (iki aşamalı seçimin birinci aşaması): `adaylar()` ucuz bir
eşleşmeyle en olası K Node'u daraltır. Dispatcher yöntemin ne olduğunu
bilmez — bugün kelime örtüşmesi, yarın embedding; mimari değişmez.
"""

from __future__ import annotations

import importlib.util
import inspect
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import parametre as parametre_modulu
from .yardimci import ortusme_puani
from .node import AGIR, HAFIF, MOD, PLUGIN, Node

logger = logging.getLogger("govde")

AD_DESENI = re.compile(r"^[\w\-]{1,64}$", re.UNICODE)
TETIK_AZAMI = 160

# Gerekçenin somut sayılması için en az bu kadar olmalı.
GEREKCE_ASGARI_KARAKTER = 12
GEREKCE_ASGARI_KELIME = 3

# Sezgisel: bunlar tek başına gerekçe değildir, yalnızca niyet beyanıdır.
SOYUT_IFADELER = (
    "güvenli olsun",
    "guvenli olsun",
    "emin olmak",
    "her ihtimale karşı",
    "her ihtimale karsi",
    "gerekebilir",
    "olur da",
    "garanti olsun",
    "ne olur ne olmaz",
)


@dataclass
class Red:
    ad: str
    kaynak: str
    sebep: str


class NodeDefteri:
    def __init__(self) -> None:
        self._nodelar: Dict[str, Node] = {}
        self._redler: List[Red] = []
        self._oncelikler: Dict[str, int] = {}
        self._kaynaklar: Dict[str, str] = {}
        self._cakismalar: List[str] = []
        # Ayrı süreçte çalıştırmak için Node'un geldiği dosya lazım.
        self._yollar: Dict[str, Path] = {}
        self._uyarilar: List[Tuple[str, str]] = []

    # ------------------------------------------------------------------ #
    # Okuma
    # ------------------------------------------------------------------ #

    @property
    def nodelar(self) -> List[Node]:
        return list(self._nodelar.values())

    @property
    def redler(self) -> List[Red]:
        return list(self._redler)

    @property
    def uyarilar(self) -> List[Tuple[str, str]]:
        return list(self._uyarilar)

    def yol(self, ad: str) -> Optional[Path]:
        """Node'un geldiği dosya. Elle kaydedilen Node'larda None."""
        return self._yollar.get(ad)

    def bul(self, ad: str) -> Optional[Node]:
        return self._nodelar.get(ad)

    def __len__(self) -> int:
        return len(self._nodelar)

    # ------------------------------------------------------------------ #
    # Kayıt
    # ------------------------------------------------------------------ #

    def kaydet(self, node: Node, kaynak: str = "(elle)", oncelik: int = 0) -> bool:
        ad = getattr(node, "ad", "") or node.__class__.__name__
        hata = self._denetle(node)
        if hata:
            self._redler.append(Red(ad=ad, kaynak=kaynak, sebep=hata))
            logger.warning("Node reddedildi (%s): %s — %s", kaynak, ad, hata)
            return False

        if ad in self._nodelar:
            # Denetim bulgusu B-07: çakışma sessiz ve sıraya bağlıydı —
            # gelen kutusundaki bir dosya, künyeli ve onaylanmış kurulu
            # bir Node'u eziyordu. Artık öncelik açık bir kural:
            # yüksek öncelikli kazanır, çakışma her hâlükârda bildirilir.
            eski_oncelik = self._oncelikler.get(ad, 0)
            eski_kaynak = self._kaynaklar.get(ad, "?")
            if oncelik > eski_oncelik:
                sebep = (
                    f"'{ad}' iki yerde tanımlı: {eski_kaynak} yerine "
                    f"{kaynak} kullanılıyor (öncelik {oncelik} > {eski_oncelik})"
                )
                self._cakismalar.append(sebep)
                logger.warning("Node çakışması: %s", sebep)
                self._nodelar[ad] = node
                self._oncelikler[ad] = oncelik
                self._kaynaklar[ad] = kaynak
                return True

            sebep = (
                f"'{ad}' adında bir Node zaten kayıtlı "
                f"({eski_kaynak}); {kaynak} yok sayıldı"
            )
            self._cakismalar.append(sebep)
            self._redler.append(Red(ad=ad, kaynak=kaynak, sebep=sebep))
            logger.warning("Node çakışması: %s", sebep)
            return False

        uyari = self._sezgisel_denetim(node)
        if uyari:
            self._uyarilar.append((ad, uyari))
            logger.warning("Node kaydedildi ama şüpheli: %s — %s", ad, uyari)

        self._nodelar[ad] = node
        self._oncelikler[ad] = oncelik
        self._kaynaklar[ad] = kaynak
        logger.info("Node kaydedildi: %s [%s]", ad, node.agirlik)
        return True

    @staticmethod
    def _denetle(node: Node) -> Optional[str]:
        ad = getattr(node, "ad", "")
        if not ad or not AD_DESENI.match(ad):
            return "geçersiz ad (harf, rakam, alt çizgi, tire)"

        if type(node).calistir is Node.calistir:
            return "calistir() uygulanmamış"

        tetik = (getattr(node, "tetik_ifadesi", "") or "").strip()
        if not tetik:
            return "tetik_ifadesi boş — Dispatcher bu Node'u seçemez"
        if len(tetik) > TETIK_AZAMI:
            return (
                f"tetik_ifadesi çok uzun ({len(tetik)} karakter, en fazla "
                f"{TETIK_AZAMI}) — Dispatcher prompt'unu sulandırır"
            )

        agirlik = (getattr(node, "agirlik", "") or "").strip().lower()
        if agirlik not in (HAFIF, AGIR):
            return f"ağırlık '{agirlik}' geçersiz — '{HAFIF}' ya da '{AGIR}' olmalı"

        gerekce = (getattr(node, "gerekce", "") or "").strip()
        if not gerekce:
            return "gerekçe yok — her ağırlık ataması somut bir gerekçe taşımalı"
        if (
            len(gerekce) < GEREKCE_ASGARI_KARAKTER
            or len(gerekce.split()) < GEREKCE_ASGARI_KELIME
        ):
            return f"gerekçe fazla kısa: {gerekce!r}"

        tur = (getattr(node, "tur", PLUGIN) or "").strip().lower()
        if tur not in (PLUGIN, MOD):
            return f"tür '{tur}' geçersiz — '{PLUGIN}' ya da '{MOD}' olmalı"

        params = getattr(node, "parametreler", {})
        param_sorunlari = parametre_modulu.denetle(params)
        if param_sorunlari:
            return param_sorunlari[0]

        menu = getattr(node, "menu", "")
        menu_sorunlari = parametre_modulu.menuleri_denetle(menu)
        if menu_sorunlari:
            return menu_sorunlari[0]
        if parametre_modulu.menuleri_coz(menu) and tur == MOD:
            return "bir 'mod' menüye konamaz — tek başına çalışamaz"

        return None

    @staticmethod
    def _sezgisel_denetim(node: Node) -> Optional[str]:
        gerekce = (getattr(node, "gerekce", "") or "").lower()
        for ifade in SOYUT_IFADELER:
            if ifade in gerekce:
                return (
                    f"gerekçe soyut görünüyor ('{ifade}') — Node'un ne yaptığına "
                    "dair somut bir ifade beklenir"
                )
        return None

    # ------------------------------------------------------------------ #
    # Keşif
    # ------------------------------------------------------------------ #

    @property
    def cakismalar(self) -> List[str]:
        """Aynı ada sahip birden fazla Node bulunan yerler."""
        return list(self._cakismalar)

    def klasoru_tara(self, klasor: Path, oncelik: int = 0) -> None:
        klasor = Path(klasor)
        if not klasor.is_dir():
            logger.info("Node klasörü yok, atlanıyor: %s", klasor)
            return

        for dosya in sorted(klasor.glob("*.py")):
            if dosya.name.startswith("_"):
                continue
            # nodes/taslak/ TARANMAZ: ağır modelin yazdığı taslaklar insan
            # onayı olmadan çalıştırılmaz (bkz. core/node_yazar.py).
            if dosya.parent.name == "taslak":
                continue
            self._dosyayi_yukle(dosya, oncelik)

        logger.info(
            "Node taraması bitti: %d kayıtlı, %d reddedildi.",
            len(self._nodelar),
            len(self._redler),
        )

    def _dosyayi_yukle(self, dosya: Path, oncelik: int = 0) -> None:
        try:
            spec = importlib.util.spec_from_file_location(
                f"nodes.{dosya.stem}", dosya
            )
            modul = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modul)
        except Exception as exc:  # noqa: BLE001
            # Bozuk bir Node gövdeyi düşürmez.
            self._redler.append(
                Red(
                    ad=dosya.stem,
                    kaynak=f"{dosya.parent.name}/{dosya.name}",
                    sebep=f"yüklenemedi: {exc}",
                )
            )
            logger.error("Node dosyası yüklenemedi (%s): %s", dosya.name, exc)
            return

        bulundu = False
        for _, nesne in inspect.getmembers(modul, inspect.isclass):
            if not issubclass(nesne, Node) or nesne is Node:
                continue
            if nesne.__module__ != modul.__name__:
                continue  # import edilmiş başka bir Node, tekrar kaydetme
            bulundu = True
            try:
                yeni = nesne()
                if self.kaydet(
                    yeni,
                    kaynak=f"{dosya.parent.name}/{dosya.name}",
                    oncelik=oncelik,
                ):
                    self._yollar[getattr(yeni, "ad", "")] = dosya
            except Exception as exc:  # noqa: BLE001
                self._redler.append(
                    Red(
                        ad=nesne.__name__,
                        kaynak=dosya.name,
                        sebep=f"örneklenemedi: {exc}",
                    )
                )
                logger.error("Node örneklenemedi (%s): %s", nesne.__name__, exc)

        if not bulundu:
            logger.debug("%s içinde Node bulunamadı.", dosya.name)

    # ------------------------------------------------------------------ #
    # Ön eleme — iki aşamalı seçimin 1. aşaması
    # ------------------------------------------------------------------ #

    def adaylar(self, istek: str, k: int = 5) -> List[Node]:
        """
        Ucuz eşleşme: `tetik_ifadesi`, `ad` ve parametre adları üzerinden
        kelime örtüşmesi. Model ÇAĞRILMAZ. Node sayısı azken bile bu
        aşama kurulur; sonradan yöntemi güçlendirilir, mimari değişmez.
        """
        if not self._nodelar:
            return []

        puanli = []
        for node in self._nodelar.values():
            puan = ortusme_puani(
                istek,
                node.ad,
                f"{node.tetik_ifadesi} {' '.join(node.parametreler)}",
            )
            puanli.append((puan, node))

        puanli.sort(key=lambda ikili: ikili[0], reverse=True)
        secili = [node for puan, node in puanli if puan > 0][:k]
        # Hiçbiri tutmadıysa Dispatcher'ı boş bırakmamak için ilk K'yı ver;
        # nihai seçimi zaten model yapacak.
        return secili or self.nodelar[:k]


def _kelimeler(metin: str) -> set:
    return {
        parca
        for parca in re.split(r"\W+", (metin or "").lower(), flags=re.UNICODE)
        if len(parca) > 2
    }
