"""
Model Ölçer — hangi model hangi rolde?
----------------------------------------
Model seçimi tahminle yapılamaz. Aynı model bir makinede hızlı, başka
bir makinede VRAM'e sığmadığı için on kat yavaş olabilir; sohbette
akıcı bir model Karar Modu'nda uzun uzun "düşünüp" dakikalar
harcayabilir.

Bu modül kurulu bütün modelleri üç sınavdan geçirir:

    sohbet  Serbest metin, Türkçe. Günlük kullanımın karşılığı.
    karar   format=json ile Dispatcher planı. Her istekte çalışır.
    kod     format=json ile Node tasarımı. Node yazımının karşılığı.

Üçü ayrı ölçülür çünkü bir model birinde iyi diğerinde kötü olabilir —
ölçüm bunu ortaya çıkarmak için var.

NE ÖLÇÜLMEZ: kalite. Bu modül "çalışan Node yazabiliyor mu" sorusunu
cevaplamaz; onu `agir_model_karsilastir.py` gerçek Node yazdırarak
ölçer. Buradaki sonuç bir ÖN ELEMEDİR.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

logger = logging.getLogger("govde")

SOHBET_SORUSU = (
    "Bir cümleyle açıkla: yerel bir dil modeli neden bulut modelinden "
    "daha hızlı yanıt verebilir?"
)

KARAR_SORUSU = (
    "Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:\n"
    '{"adimlar": [{"node": "ad"}]}\n\n'
    "Kullanılabilir araçlar:\n"
    "- dosya_oku: Bir dosyanın içeriğini okumak gerektiğinde.\n"
    "- metin_ozetle: Bir metni özetlemek gerektiğinde.\n\n"
    "İstek: /tmp/deneme.txt dosyasını oku ve özetle"
)

KOD_SORUSU = (
    "Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:\n"
    '{"ad": "kelime_say", "kod": "<python kodu>"}\n\n'
    "Görev: bir metindeki kelime sayısını döndüren tek satırlık bir "
    "Python fonksiyonu yaz."
)

# Rol eşikleri. Aşan model o rol için aday sayılmaz.
HAFIF_AZAMI_SANIYE = 15      # her istekte çalışır, yavaş olamaz
AGIR_AZAMI_SANIYE = 120      # seyrek çalışır, biraz beklenebilir
ZAMAN_ASIMI = 300            # tek sınav için üst sınır


@dataclass
class SinavSonucu:
    sure: float = 0.0
    hiz: float = 0.0
    gecerli: bool = False
    hata: str = ""


@dataclass
class ModelOlcumu:
    ad: str
    boyut_gb: float = 0.0
    yerlesim: str = ""           # "100% GPU" / "23%/77% CPU/GPU"
    sohbet: SinavSonucu = field(default_factory=SinavSonucu)
    karar: SinavSonucu = field(default_factory=SinavSonucu)
    kod: SinavSonucu = field(default_factory=SinavSonucu)
    hata: str = ""

    @property
    def olculdu(self) -> bool:
        return not self.hata

    @property
    def tam_gpu(self) -> bool:
        return "100% GPU" in self.yerlesim

    @property
    def hafif_aday(self) -> bool:
        return (
            self.olculdu
            and self.karar.gecerli
            and self.karar.sure <= HAFIF_AZAMI_SANIYE
            and self.sohbet.sure <= HAFIF_AZAMI_SANIYE
        )

    @property
    def agir_aday(self) -> bool:
        return (
            self.olculdu
            and self.kod.gecerli
            and self.kod.sure <= AGIR_AZAMI_SANIYE
        )


@dataclass
class OlcumRaporu:
    olcumler: List[ModelOlcumu] = field(default_factory=list)
    hafif_oneri: str = ""
    agir_oneri: str = ""
    gereksizler: List[tuple] = field(default_factory=list)  # (ad, sebep)

    def bul(self, ad: str) -> Optional[ModelOlcumu]:
        for o in self.olcumler:
            if o.ad == ad:
                return o
        return None


class ModelOlcer:
    def __init__(self, model_client, bildir: Optional[Callable[[str], None]] = None):
        self.istemci = model_client
        self._bildir = bildir or (lambda m: logger.info("[ölçüm] %s", m))

    # ------------------------------------------------------------------ #

    def olc(self, modeller: Optional[List[str]] = None) -> OlcumRaporu:
        hedefler = modeller or self.istemci.list_available()
        rapor = OlcumRaporu()

        for ad in hedefler:
            self._bildir(f"{ad} ölçülüyor…")
            rapor.olcumler.append(self._tek_model(ad))

        self._oner(rapor)
        return rapor

    def _tek_model(self, ad: str) -> ModelOlcumu:
        olcum = ModelOlcumu(ad=ad)

        # Isınma: ilk çağrı model yüklemesini içerir, ölçüme katılmaz.
        try:
            self._sor(ad, "merhaba", json_modu=False)
        except Exception as exc:  # noqa: BLE001
            olcum.hata = str(exc)[:120]
            return olcum

        olcum.boyut_gb, olcum.yerlesim = self._yerlesim(ad)
        olcum.sohbet = self._sinav(ad, SOHBET_SORUSU, json_modu=False)
        olcum.karar = self._sinav(ad, KARAR_SORUSU)
        olcum.kod = self._sinav(ad, KOD_SORUSU)
        return olcum

    def _sinav(self, ad: str, soru: str, json_modu: bool = True) -> SinavSonucu:
        try:
            metin, sure = self._sor(ad, soru, json_modu=json_modu)
        except Exception as exc:  # noqa: BLE001
            return SinavSonucu(hata=str(exc)[:100])

        gecerli = _json_gecerli(metin) if json_modu else bool(metin.strip())
        # Kaba hız: üretilen karakter / süre. Jeton sayacı sağlayıcı
        # sözleşmesinde yok; karşılaştırma için bu yeterli.
        hiz = (len(metin) / 4) / sure if sure else 0.0
        return SinavSonucu(sure=sure, hiz=hiz, gecerli=gecerli)

    def _sor(self, model: str, prompt: str, json_modu: bool = True):
        """
        Doğrudan sağlayıcıya gider: ölçüm, config'deki rol atamalarından
        bağımsız olmalı (o atamaları ölçmek için buradayız).

        JSON sınavları `karar()` ile yapılır — Karar Modu tam olarak
        odur. Serbest metin `sohbet()` ile.
        """
        saglayici = self.istemci.saglayici
        basla = time.time()
        if json_modu:
            metin = saglayici.karar(prompt, model, zaman_asimi=ZAMAN_ASIMI)
        else:
            metin = saglayici.sohbet(
                messages=[{"role": "user", "content": prompt}],
                model=model,
                stream=False,
                zaman_asimi=ZAMAN_ASIMI,
            )
        return metin, time.time() - basla

    @staticmethod
    def _yerlesim(ad: str):
        """`ollama ps` çıktısından boyut ve CPU/GPU dağılımı."""
        try:
            r = subprocess.run(
                ["ollama", "ps"], capture_output=True, text=True, timeout=10
            )
        except Exception:  # noqa: BLE001
            return 0.0, ""
        for satir in r.stdout.splitlines():
            if not satir.startswith(ad.split(":")[0]):
                continue
            boyut = re.search(r"([\d.]+)\s*GB", satir)
            yerlesim = re.search(r"(\d+%/\d+% CPU/GPU|\d+% GPU|\d+% CPU)", satir)
            return (
                float(boyut.group(1)) if boyut else 0.0,
                yerlesim.group(1) if yerlesim else "",
            )
        return 0.0, ""

    # ------------------------------------------------------------------ #
    # Öneri
    # ------------------------------------------------------------------ #

    @staticmethod
    def _oner(rapor: OlcumRaporu) -> None:
        hafifler = [o for o in rapor.olcumler if o.hafif_aday]
        agirlar = [o for o in rapor.olcumler if o.agir_aday]

        if hafifler:
            # Hafif rol her istekte çalışır: en hızlı karar veren kazanır.
            # Eşitlikte tam GPU'da olan tercih edilir.
            rapor.hafif_oneri = min(
                hafifler, key=lambda o: (o.karar.sure, not o.tam_gpu)
            ).ad

        if agirlar:
            # Ağır rolde hız tek ölçüt DEĞİL: yavaşlık yetenek göstergesi
            # olmadığı gibi hızlılık da değildir. Burada yalnızca ön eleme
            # yapılır; kesin karar gerçek Node yazdırarak verilir.
            rapor.agir_oneri = min(agirlar, key=lambda o: o.kod.sure).ad

        rapor.gereksizler = ModelOlcer._gereksizler(rapor)

    @staticmethod
    def _gereksizler(rapor: OlcumRaporu) -> List[tuple]:
        """
        Silinmesi ÖNERİLEN modeller. Asla otomatik silinmez — yalnızca
        gerekçesiyle listelenir ve komutu kullanıcıya verilir.
        """
        oneriler = []
        secililer = {rapor.hafif_oneri, rapor.agir_oneri}

        for o in rapor.olcumler:
            if o.ad in secililer:
                continue
            if not o.olculdu:
                oneriler.append((o.ad, "ölçülemedi: %s" % o.hata[:60]))
                continue

            sebepler = []
            if o.yerlesim and not o.tam_gpu:
                sebepler.append("VRAM'e sığmıyor (%s)" % o.yerlesim)
            if o.karar.sure > HAFIF_AZAMI_SANIYE and o.kod.sure > AGIR_AZAMI_SANIYE:
                sebepler.append("iki rolde de eşiği aşıyor")
            if not o.karar.gecerli and not o.kod.gecerli:
                sebepler.append("JSON biçimine uymuyor")

            # Daha küçük VE daha hızlı bir alternatif varsa gereksizdir.
            daha_iyi = [
                b
                for b in rapor.olcumler
                if b.ad != o.ad
                and b.olculdu
                and b.boyut_gb
                and o.boyut_gb
                and b.boyut_gb <= o.boyut_gb
                and b.karar.sure <= o.karar.sure
                and b.kod.sure <= o.kod.sure
                and b.karar.gecerli
                and b.kod.gecerli
            ]
            if daha_iyi:
                sebepler.append(
                    "%s her ölçüde daha iyi ve daha küçük" % daha_iyi[0].ad
                )

            if sebepler:
                oneriler.append((o.ad, "; ".join(sebepler)))
        return oneriler


def _json_gecerli(metin: str) -> bool:
    try:
        json.loads((metin or "").strip())
        return True
    except Exception:  # noqa: BLE001
        return False




# --------------------------------------------------------------------- #
# Sunum
# --------------------------------------------------------------------- #


def tablo(rapor: OlcumRaporu) -> str:
    satirlar = [
        "%-24s %8s %-16s %7s %7s %7s %9s"
        % ("model", "boyut", "yerleşim", "sohbet", "karar", "kod", "jeton/sn"),
        "-" * 92,
    ]
    for o in sorted(rapor.olcumler, key=lambda x: (not x.olculdu, x.karar.sure)):
        if not o.olculdu:
            satirlar.append("%-24s  ÖLÇÜLEMEDİ: %s" % (o.ad, o.hata[:50]))
            continue
        satirlar.append(
            "%-24s %6.1fGB %-16s %6.1fs %6.1fs %6.1fs %8.1f%s"
            % (
                o.ad,
                o.boyut_gb,
                o.yerlesim or "?",
                o.sohbet.sure,
                o.karar.sure,
                o.kod.sure,
                o.kod.hiz,
                "" if (o.karar.gecerli and o.kod.gecerli) else "  JSON!",
            )
        )
    return "\n".join(satirlar)


def silme_komutlari(rapor: OlcumRaporu) -> str:
    if not rapor.gereksizler:
        return ""
    satirlar = ["# Gereksiz görünen modeller — SİLMEDEN ÖNCE OKUYUN:"]
    for ad, sebep in rapor.gereksizler:
        satirlar.append("#   %s: %s" % (ad, sebep))
    satirlar.append("")
    satirlar += ["ollama rm %s" % ad for ad, _ in rapor.gereksizler]
    return "\n".join(satirlar)
