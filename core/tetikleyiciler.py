"""
Kullanıcı Tetikleyicileri — modelin hiç düşünmediği yol
--------------------------------------------------------
Dispatcher'a giden iki yol vardır:

  1. TETİKLEYİCİ YOLU (bu dosya)
     Kullanıcı "ekran görüntüsü al" der, doğrudan o Node çalışır.
     Model KARAR ÜRETMEZ, hiç çağrılmaz. Anında, ucuz, öngörülebilir.
     Kuralları kullanıcı kendi yazar.

  2. KARAR YOLU
     Cümlede bir eylem fiili var ama tetikleyici yok. Bu durumda
     Dispatcher hafif modele "hangi Node'lar" diye sorar (Karar Modu).

Hiçbiri tutmazsa mesaj normal sohbet olarak akar.

Tetikleyici dosyası (tetikleyiciler.yaml) İNSAN tarafından yazılır ve
tek cümlelik kurallardan oluşur:

    - de: "derin ara"
      calistir: derin_arama
      parametreler:
        konu: "{kalan}"

"{kalan}" cümlenin tetikleyiciden sonraki kısmıdır. Yani
"derin ara yapay zeka güvenliği" -> konu = "yapay zeka güvenliği".
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

logger = logging.getLogger("govde")

KALAN = "{kalan}"


@dataclass
class Tetikleyici:
    de: str
    calistir: str
    parametreler: Dict[str, str] = field(default_factory=dict)

    @property
    def anahtar(self) -> str:
        return _sadelestir(self.de)


@dataclass
class TetikEslesmesi:
    node_adi: str
    parametreler: Dict[str, str]
    tetikleyici: Tetikleyici


class TetikDefteri:
    def __init__(self) -> None:
        self._tetikler: List[Tetikleyici] = []
        self._redler: List[Tuple[str, str]] = []

    @property
    def tetikler(self) -> List[Tetikleyici]:
        return list(self._tetikler)

    @property
    def redler(self) -> List[Tuple[str, str]]:
        return list(self._redler)

    def __len__(self) -> int:
        return len(self._tetikler)

    # ------------------------------------------------------------------ #

    def ekle(self, tetik: Tetikleyici) -> bool:
        if not tetik.de or not tetik.de.strip():
            self._redler.append((tetik.calistir or "?", "'de' alanı boş"))
            return False
        if not tetik.calistir or not tetik.calistir.strip():
            self._redler.append((tetik.de, "'calistir' alanı boş"))
            return False
        if any(t.anahtar == tetik.anahtar for t in self._tetikler):
            self._redler.append((tetik.de, "aynı ifade zaten tanımlı"))
            return False
        self._tetikler.append(tetik)
        # Uzun ifadeler önce denensin: "derin ara" ile "ara" çakışmasın.
        self._tetikler.sort(key=lambda t: len(t.anahtar), reverse=True)
        return True

    def yukle(self, yol: Path) -> None:
        yol = Path(yol)
        if not yol.exists():
            logger.info("Tetikleyici dosyası yok, atlanıyor: %s", yol)
            return
        try:
            with open(yol, "r", encoding="utf-8") as f:
                veri = yaml.safe_load(f) or []
        except (OSError, yaml.YAMLError) as exc:
            # Bozuk tetikleyici dosyası gövdeyi düşürmez.
            logger.error("tetikleyiciler.yaml okunamadı: %s", exc)
            self._redler.append(("(dosya)", f"okunamadı: {exc}"))
            return

        if not isinstance(veri, list):
            self._redler.append(("(dosya)", "kök öğe bir liste olmalı"))
            return

        for satir in veri:
            if not isinstance(satir, dict):
                self._redler.append((str(satir)[:40], "her kural bir sözlük olmalı"))
                continue
            params = satir.get("parametreler") or {}
            if not isinstance(params, dict):
                self._redler.append((str(satir.get("de", "?")), "parametreler sözlük olmalı"))
                continue
            self.ekle(
                Tetikleyici(
                    de=str(satir.get("de", "")).strip(),
                    calistir=str(satir.get("calistir", "")).strip(),
                    parametreler={str(k): str(v) for k, v in params.items()},
                )
            )
        logger.info(
            "Tetikleyiciler yüklendi: %d kural, %d reddedildi.",
            len(self._tetikler),
            len(self._redler),
        )

    # ------------------------------------------------------------------ #

    def eslestir(self, metin: str) -> Optional[TetikEslesmesi]:
        """
        Cümlenin BAŞI bir tetikleyici ifadeyle başlıyorsa eşleşir.
        Baştan eşleşme kasıtlıdır: "bunu nasıl yaparım, ekran görüntüsü
        al mı demeliyim" gibi cümleler yanlışlıkla tetiklenmesin.

        Eşleştirme sadeleştirilmiş metin üzerinde yapılır (büyük/küçük
        harf, noktalama, Türkçe karaktersiz yazım), ama KALAN her zaman
        ORİJİNAL metinden alınır — yoksa "/tmp/dosya.txt" gibi bir yol
        sadeleştirme sırasında bozulurdu.
        """
        kelimeler = _kelimelere_ayir(metin)
        if not kelimeler:
            return None

        for tetik in self._tetikler:
            hedef = _kelimelere_ayir(tetik.de)
            if not hedef or len(kelimeler) < len(hedef):
                continue
            if [k for k, _ in kelimeler[: len(hedef)]] != [k for k, _ in hedef]:
                continue
            if len(kelimeler) == len(hedef):
                return self._eslesme(tetik, "")
            # Kalan: orijinal metnin, tetikleyiciden sonraki ham hali.
            bas = kelimeler[len(hedef)][1]
            return self._eslesme(tetik, metin[bas:].strip())
        return None

    @staticmethod
    def _eslesme(tetik: Tetikleyici, kalan: str) -> TetikEslesmesi:
        params = {
            ad: (kalan if deger.strip() == KALAN else deger)
            for ad, deger in tetik.parametreler.items()
        }
        return TetikEslesmesi(
            node_adi=tetik.calistir, parametreler=params, tetikleyici=tetik
        )


# Türkçe karaktersiz yazanlar da tetikleyiciyi kullanabilsin:
# "dosyayi oku" ile "dosyayı oku" aynı sayılır.
_KATLAMA = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iisSgGuUoOcC")


def _sadelestir(metin: str) -> str:
    """Küçük harf, noktalama ve Türkçe karakter katlaması."""
    metin = (metin or "").strip().lower().translate(_KATLAMA).lower()
    metin = re.sub(r"[!?.,;:]+", " ", metin)
    return re.sub(r"\s+", " ", metin).strip()


def _kelimelere_ayir(metin: str):
    """[(sadeleştirilmiş kelime, orijinaldeki başlangıç konumu), ...]"""
    sonuc = []
    for eslesme in re.finditer(r"\S+", metin or ""):
        sade = _sadelestir(eslesme.group())
        if sade:
            sonuc.append((sade, eslesme.start()))
    return sonuc
