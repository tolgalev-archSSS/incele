"""
Parça Defteri — organ ve plugin keşfi
---------------------------------------
Node'lar için `NodeDefteri` vardı; organ ve plugin'ler elle kayıtlıydı
(`girdi.KAYIT` sözlüğü). Bu, model bir organ yazdığında sorun
çıkarıyordu: dosya `organlar/` altına düşüyor ama kimse yüklemiyordu —
ölü doğuyordu.

Bu modül aynı deseni organ ve plugin'e taşır: klasör taranır, sınıflar
bulunur, denetlenir, kaydedilir. Bozuk bir parça gövdeyi DÜŞÜRMEZ:
reddedilir, sebebi kaydedilir, ekranda görünür.

DENETİM — Node'lardaki ilkeyle aynı
------------------------------------
Nesnel eksikler (ad yok, sınıf yanlış, zorunlu metot yok) kaydı
engeller. Tahmine dayalı hiçbir şey engellemez.
"""

from __future__ import annotations

import importlib.util
import inspect
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .girdi import GirdiOrgani
from .plugin import Plugin, PluginKaydi

logger = logging.getLogger("govde")

AD_DESENI = re.compile(r"^[\w\-]{1,64}$", re.UNICODE)


@dataclass
class Red:
    ad: str
    kaynak: str
    sebep: str


@dataclass
class ParcaDefteri:
    """Organ ve plugin kayıtlarını tutar."""

    organlar: Dict[str, GirdiOrgani] = field(default_factory=dict)
    pluginler: Dict[str, PluginKaydi] = field(default_factory=dict)
    redler: List[Red] = field(default_factory=list)
    _yollar: Dict[str, Path] = field(default_factory=dict)

    # ------------------------------------------------------------------ #

    def yol(self, ad: str) -> Optional[Path]:
        return self._yollar.get(ad)

    def organ_bul(self, ad: str) -> Optional[GirdiOrgani]:
        return self.organlar.get(ad)

    def plugin_bul(self, ad: str) -> Optional[PluginKaydi]:
        return self.pluginler.get(ad)

    def calisabilir_pluginler(self) -> List[Plugin]:
        """
        Dispatcher'ın aday havuzuna girecek plugin'ler — eksik Node
        bağımlılığı olanlar hariç (seçilse bile çalışamayacaklardı,
        adaylıkta göstermek yalnızca kafa karıştırır).
        """
        return [k.plugin for k in self.pluginler.values() if k.calisabilir]

    # ------------------------------------------------------------------ #

    def organlari_tara(self, klasor: Path) -> None:
        self._tara(klasor, GirdiOrgani, self._organ_kaydet)

    def pluginleri_tara(self, klasor: Path, node_adlari=None) -> None:
        self._node_adlari = set(node_adlari or [])
        self._tara(klasor, Plugin, self._plugin_kaydet)

    def _tara(self, klasor: Path, taban, kaydedici) -> None:
        klasor = Path(klasor)
        if not klasor.is_dir():
            logger.debug("Klasör yok, atlanıyor: %s", klasor)
            return

        for dosya in sorted(klasor.glob("*.py")):
            if dosya.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(
                    f"{klasor.name}.{dosya.stem}", dosya
                )
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
            except Exception as exc:  # noqa: BLE001
                # Bozuk bir parça gövdeyi düşürmez.
                self.redler.append(
                    Red(
                        ad=dosya.stem,
                        kaynak=f"{klasor.name}/{dosya.name}",
                        sebep=f"yüklenemedi: {exc}",
                    )
                )
                logger.error("Parça yüklenemedi (%s): %s", dosya.name, exc)
                continue

            for _, nesne in inspect.getmembers(modul, inspect.isclass):
                if (
                    not issubclass(nesne, taban)
                    or nesne is taban
                    or nesne.__module__ != modul.__name__
                ):
                    continue
                try:
                    kaydedici(nesne(), f"{klasor.name}/{dosya.name}", dosya)
                except Exception as exc:  # noqa: BLE001
                    self.redler.append(
                        Red(
                            ad=getattr(nesne, "ad", nesne.__name__),
                            kaynak=f"{klasor.name}/{dosya.name}",
                            sebep=f"örneklenemedi: {exc}",
                        )
                    )

    # ------------------------------------------------------------------ #

    def _organ_kaydet(self, organ, kaynak: str, yol: Path) -> None:
        ad = getattr(organ, "ad", "")
        hata = self._temel_denetim(ad, organ, "baslat")
        if hata:
            self.redler.append(Red(ad=ad or yol.stem, kaynak=kaynak, sebep=hata))
            logger.warning("Organ reddedildi (%s): %s", kaynak, hata)
            return
        if ad in self.organlar:
            self.redler.append(
                Red(ad=ad, kaynak=kaynak, sebep=f"'{ad}' zaten kayıtlı")
            )
            return
        self.organlar[ad] = organ
        self._yollar[ad] = yol
        logger.info("Organ kaydedildi: %s", ad)

    def _plugin_kaydet(self, plugin, kaynak: str, yol: Path) -> None:
        ad = getattr(plugin, "ad", "")
        hata = self._temel_denetim(ad, plugin, "calistir")
        if not hata and not (getattr(plugin, "baslik", "") or ad):
            hata = "baslik boş"
        if hata:
            self.redler.append(Red(ad=ad or yol.stem, kaynak=kaynak, sebep=hata))
            logger.warning("Plugin reddedildi (%s): %s", kaynak, hata)
            return
        if ad in self.pluginler:
            self.redler.append(
                Red(ad=ad, kaynak=kaynak, sebep=f"'{ad}' zaten kayıtlı")
            )
            return

        # Eksik Node bağımlılığı kaydı ENGELLEMEZ: plugin görünür kalır
        # ve neyin eksik olduğu söylenir. Kullanıcı eksik Node'u kurup
        # plugin'i çalışır hale getirebilir.
        gerekli = list(getattr(plugin, "gerekli_nodelar", []) or [])
        eksik = [n for n in gerekli if n not in getattr(self, "_node_adlari", set())]

        self._menu_json_uygula(plugin, yol)

        self.pluginler[ad] = PluginKaydi(
            ad=ad, plugin=plugin, yol=str(yol), eksik_nodelar=eksik
        )
        self._yollar[ad] = yol
        if eksik:
            logger.warning("Plugin kaydedildi ama eksik Node var: %s → %s", ad, eksik)
        else:
            logger.info("Plugin kaydedildi: %s", ad)

    @staticmethod
    def _menu_json_uygula(plugin, yol: Path) -> None:
        """
        Bölüm 65 — her plugin'in yanında düzenlenebilir bir menü
        künyesi (`<ad>.menu.json`) olur:

            - Dosya VARSA: içindeki `menu`/`baslik`/`ust_menu` alanları
              plugin nesnesinin kod içi değerlerinin ÜZERİNE yazılır.
              Kullanıcı Python dosyasına dokunmadan menü yerini
              değiştirebilir.
            - Dosya YOKSA: kod içindeki bugünkü değerlerle oluşturulur
              — böylece kullanıcının düzenleyeceği bir başlangıç
              noktası olur.

        Referans edilen menü adı sistemde yoksa kendiliğinden oluşur —
        `menuler()` menüleri hangi plugin/Node'un `menu` alanını
        taşıdığından türetiyor, ayrı bir "menü listesi" tutmuyor.
        """
        json_yolu = yol.with_suffix("").with_suffix(".menu.json")
        if json_yolu.exists():
            try:
                veri = json.loads(json_yolu.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                logger.warning("Menü künyesi okunamadı (%s): %s", json_yolu, exc)
                return
            if "menu" in veri:
                plugin.menu = veri["menu"]
            if "baslik" in veri:
                plugin.baslik = veri["baslik"]
            if "ust_menu" in veri:
                plugin.ust_menu = bool(veri["ust_menu"])
            return

        varsayilan = {
            "menu": getattr(plugin, "menu", ""),
            "baslik": getattr(plugin, "baslik", "") or plugin.ad,
            "ust_menu": bool(getattr(plugin, "ust_menu", False)),
        }
        try:
            json_yolu.write_text(
                json.dumps(varsayilan, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            # Yazılamaması kaydı ENGELLEMEZ — salt-okunur bir dizin
            # olabilir, plugin yine kod içindeki değerleriyle çalışır.
            logger.warning("Menü künyesi oluşturulamadı (%s): %s", json_yolu, exc)

    @staticmethod
    def _temel_denetim(ad: str, nesne, zorunlu_metot: str) -> Optional[str]:
        if not ad or not AD_DESENI.match(ad):
            return "geçersiz ad (harf, rakam, alt çizgi, tire)"
        islev = getattr(type(nesne), zorunlu_metot, None)
        taban = type(nesne).__mro__[1]
        if islev is None or islev is getattr(taban, zorunlu_metot, None):
            return f"{zorunlu_metot}() uygulanmamış"
        return None
