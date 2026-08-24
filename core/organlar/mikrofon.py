"""
Mikrofon Organı — sürekli dinleyen girdi organı
-------------------------------------------------
Bölüm 17.3'te tarif edilen ikinci girdi kaynağı. Slot'a DEĞİL, girdi
kapısına bağlanır: ortada bir istek yokken sinyal üretir, yani bir turu
kendisi başlatabilmelidir.

Kendi thread'inde çalışır. İstek yoluna konsaydı, kullanıcı mesaj
yazarken mikrofonu beklemek zorunda kalırdı — kasma organ sayısından
değil, sürekli çalışan işi yanlış kapıya koymaktan gelir.

BAĞIMLILIKLAR İSTEĞE BAĞLIDIR
------------------------------
Ses yakalama ve çözümleme, gövdenin çekirdek bağımlılıklarına
(`requests`, `PyYAML`) eklenmez. Kurulu değilse organ başlamaz ve
NE EKSİK OLDUĞUNU söyler — sessizce çalışmamak yerine.

    pip install sounddevice faster-whisper

Alternatif olarak `arecord` + `whisper.cpp` gibi harici araçlar da
kullanılabilir; bu dosya yalnızca bir uygulamadır, sözleşme
`core/girdi.GirdiOrgani`'dir.

VARSAYILAN KAPALI
-----------------
`config.yaml -> organlar.mikrofon`. Açmak bilinçli bir karardır:
mikrofon dinlemek, gövdeye verilen en mahrem yetkidir.
"""

from __future__ import annotations

import logging
import queue
import threading
from typing import Callable, Optional

from ..girdi import GirdiOrgani

logger = logging.getLogger("govde")

ORNEKLEME_HIZI = 16000
BLOK_SANIYE = 0.5
SESSIZLIK_ESIGI = 0.01      # bunun altı sessizlik sayılır
SESSIZLIK_SURESI = 1.0      # bu kadar sessizlikten sonra kayıt biter
ASGARI_KONUSMA = 0.6        # bundan kısa sesler yok sayılır (öksürük vb.)
AZAMI_KONUSMA = 30.0        # tek seferde bu kadardan uzun dinlenmez


class Eksik(Exception):
    """Gereken bir kütüphane kurulu değil."""


def _bagimliliklari_yukle():
    """
    İçe aktarmayı çalışma anına bırakır: kurulu değilse gövde yine
    açılır, yalnızca bu organ başlamaz.
    """
    try:
        import numpy
        import sounddevice
    except ImportError as exc:
        raise Eksik(
            "ses yakalama için 'sounddevice' ve 'numpy' gerekli "
            "(pip install sounddevice numpy)"
        ) from exc
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise Eksik(
            "ses çözümleme için 'faster-whisper' gerekli "
            "(pip install faster-whisper)"
        ) from exc
    return numpy, sounddevice, WhisperModel


class MikrofonOrgani(GirdiOrgani):
    ad = "mikrofon"

    def __init__(self, model_adi: str = "base", dil: str = "tr"):
        self.model_adi = model_adi
        self.dil = dil
        self._calisiyor = False
        self._thread: Optional[threading.Thread] = None
        self._kuyruk: "queue.Queue" = queue.Queue()

    # ------------------------------------------------------------------ #

    @staticmethod
    def bagimliliklari_dene() -> None:
        """Eksik varsa Eksik fırlatır. `/organ` bunu sorup gösterir."""
        _bagimliliklari_yukle()

    def baslat(self, gonder: Callable[[str], None]) -> None:
        """
        BLOKLAMAZ: kendi thread'ini açar. Bağımlılık eksikse Eksik
        fırlatır; girdi kapısı bunu yakalar, loglar ve diğer organlarla
        devam eder (bir organın patlaması gövdeyi düşürmez).
        """
        numpy, sounddevice, WhisperModel = _bagimliliklari_yukle()

        logger.info("Ses modeli yükleniyor: %s", self.model_adi)
        try:
            model = WhisperModel(self.model_adi, device="cpu", compute_type="int8")
        except Exception as exc:  # noqa: BLE001
            raise Eksik(f"ses modeli yüklenemedi ({self.model_adi}): {exc}") from exc

        self._calisiyor = True
        self._thread = threading.Thread(
            target=self._dongu,
            args=(gonder, numpy, sounddevice, model),
            name="mikrofon",
            daemon=True,
        )
        self._thread.start()

    def durdur(self) -> None:
        self._calisiyor = False

    # ------------------------------------------------------------------ #

    def _dongu(self, gonder, numpy, sounddevice, model) -> None:
        blok = int(ORNEKLEME_HIZI * BLOK_SANIYE)

        def geri_cagri(veri, kare_sayisi, zaman, durum):  # pragma: no cover
            if durum:
                logger.debug("Ses akışı uyarısı: %s", durum)
            self._kuyruk.put(veri.copy())

        try:
            akis = sounddevice.InputStream(
                samplerate=ORNEKLEME_HIZI,
                channels=1,
                blocksize=blok,
                callback=geri_cagri,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Mikrofon açılamadı: %s", exc)
            return

        with akis:
            logger.info("Mikrofon dinliyor.")
            while self._calisiyor:
                metin = self._bir_konusma_dinle(numpy, model)
                if metin:
                    logger.info("Mikrofondan: %s", metin[:80])
                    gonder(metin)
        logger.info("Mikrofon durdu.")

    def _bir_konusma_dinle(self, numpy, model) -> str:
        """
        Ses gelene kadar bekler, sessizlik başlayınca çözümler.

        Sürekli çözümlemek yerine konuşma bitişini beklemek kasıtlı:
        yarım cümle gövdeye gönderilirse Dispatcher anlamsız bir istek
        görür.
        """
        parcalar = []
        sessizlik = 0.0
        konusma_basladi = False

        while self._calisiyor:
            try:
                blok = self._kuyruk.get(timeout=0.5)
            except queue.Empty:
                continue

            seviye = float(numpy.abs(blok).mean())
            if seviye >= SESSIZLIK_ESIGI:
                konusma_basladi = True
                sessizlik = 0.0
                parcalar.append(blok)
            elif konusma_basladi:
                sessizlik += BLOK_SANIYE
                parcalar.append(blok)
                if sessizlik >= SESSIZLIK_SURESI:
                    break

            if len(parcalar) * BLOK_SANIYE >= AZAMI_KONUSMA:
                break

        if not parcalar or not self._calisiyor:
            return ""

        sure = len(parcalar) * BLOK_SANIYE - sessizlik
        if sure < ASGARI_KONUSMA:
            return ""   # öksürük, kapı sesi, tek heceli gürültü

        ses = numpy.concatenate(parcalar, axis=0).flatten()
        try:
            bolumler, _ = model.transcribe(ses, language=self.dil)
            return " ".join(b.text.strip() for b in bolumler).strip()
        except Exception as exc:  # noqa: BLE001
            logger.error("Ses çözümlenemedi: %s", exc)
            return ""
