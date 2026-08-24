"""
Kod Alanı — bir Node'un okuma/yazma yetkisinin sınırı
-----------------------------------------------------
İKİ KİP vardır ve varsayılan olan, orijinal dosyalara HİÇ dokunmaz.

  cikti  (varsayılan)
      Kaynak dosyalar yalnızca OKUNUR. Sonuç, ayarlanan çıktı dizininde
      zaman damgalı bir klasöre yazılır:

          cikti_dizini/2026-07-29_1432/alt/dizin/a.py

      Orijinal hiç değişmediği için geri alacak bir şey yoktur; git
      gerekmez. Her iş kendi klasöründe durur, yani doğal bir geçmiş
      oluşur ve iki iş birbirini ezmez.

  yerinde
      Dosyalar bulundukları yerde değiştirilir. Bu kipte git ZORUNLUDUR:
      dizin bir git deposu olmalı ve çalışma alanı temiz olmalıdır, iş
      sonunda commit atılır. Geri alma `git revert` ile yapılır.

Her iki kipte de ortak kural: yazma, izinli kökün DIŞINA çıkamaz.
`..`, mutlak yol ve sembolik bağ ile kaçış reddedilir.
"""

from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger("govde")

KIP_CIKTI = "cikti"
KIP_YERINDE = "yerinde"


class KodAlaniHatasi(Exception):
    """Okuma/yazma isteği güvenlik sınırlarını aştı ya da ortam uygun değil."""


@dataclass
class KodAlani:
    kok: Path                               # kaynak dosyaların kökü (okuma)
    kip: str = KIP_CIKTI
    cikti_kok: Optional[Path] = None        # yalnızca 'cikti' kipinde
    git_zorunlu: bool = True                # yalnızca 'yerinde' kipinde
    azami_dosya_boyutu: int = 400_000
    _calisma: Optional[Path] = field(default=None, repr=False)

    # ------------------------------------------------------------------ #
    # Yol güvenliği
    # ------------------------------------------------------------------ #

    @staticmethod
    def _sinir_icinde(kok: Path, hedef: Path) -> bool:
        return hedef == kok or kok in hedef.parents

    def cozumle(self, yol: str) -> Path:
        """Okuma yolu: kaynak kökün içinde olmak zorunda."""
        kok = self.kok.resolve()
        hedef = Path(yol).expanduser()
        hedef = hedef if hedef.is_absolute() else (kok / hedef)
        try:
            cozulmus = hedef.resolve()
        except OSError as exc:
            raise KodAlaniHatasi(f"Yol çözümlenemedi: {yol} ({exc})") from exc
        if not self._sinir_icinde(kok, cozulmus):
            raise KodAlaniHatasi(f"'{yol}' kaynak dizininin dışında. Kök: {kok}")
        return cozulmus

    def goreli(self, yol: str) -> Path:
        """Kaynak köke göre göreli yol — çıktıda aynı ağaç kurulsun diye."""
        return self.cozumle(yol).relative_to(self.kok.resolve())

    def calisma_kok(self) -> Path:
        """
        Bu işin yazacağı kök. 'cikti' kipinde zaman damgalı klasör
        (ilk çağrıda oluşturulur), 'yerinde' kipinde kaynak kökün kendisi.
        """
        if self.kip == KIP_YERINDE:
            return self.kok.resolve()
        if self._calisma is None:
            if self.cikti_kok is None:
                raise KodAlaniHatasi(
                    "Çıktı dizini ayarlanmamış. '/kod cikti <yol>' ile ayarlayın."
                )
            damga = datetime.now().strftime("%Y-%m-%d_%H%M%S")
            self._calisma = (self.cikti_kok.resolve() / damga)
            self._calisma.mkdir(parents=True, exist_ok=True)
            logger.info("Çıktı klasörü: %s", self._calisma)
        return self._calisma

    def yazma_yolu(self, yol: str) -> Path:
        hedef = (self.calisma_kok() / self.goreli(yol)).resolve()
        if not self._sinir_icinde(self.calisma_kok().resolve(), hedef):
            raise KodAlaniHatasi(f"'{yol}' yazma kökünün dışında.")
        return hedef

    # ------------------------------------------------------------------ #
    # Okuma / yazma
    # ------------------------------------------------------------------ #

    def oku(self, yol: str) -> str:
        hedef = self.cozumle(yol)
        if not hedef.is_file():
            raise KodAlaniHatasi(f"Dosya bulunamadı: {hedef}")
        if hedef.stat().st_size > self.azami_dosya_boyutu:
            raise KodAlaniHatasi(
                f"Dosya çok büyük ({hedef.stat().st_size} bayt): {hedef.name}"
            )
        return hedef.read_text(encoding="utf-8", errors="replace")

    def yaz(self, yol: str, icerik: str) -> Path:
        """Atomik yazma. 'cikti' kipinde orijinale DOKUNULMAZ."""
        if len(icerik) > self.azami_dosya_boyutu:
            raise KodAlaniHatasi("Yazılacak içerik boyut sınırını aşıyor.")
        hedef = self.yazma_yolu(yol)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        tmp = hedef.with_name(hedef.name + ".govde-tmp")
        tmp.write_text(icerik, encoding="utf-8")
        tmp.replace(hedef)
        logger.info("Yazıldı: %s", hedef)
        return hedef

    def kopyala_calismaya(self, yol: str) -> Path:
        """
        Kaynak dosyanın bir kopyasını çalışma köküne koyar. Yerinde
        düzenleyen araçlar (aider gibi) orijinale değil bu kopyaya
        dokunur. 'yerinde' kipinde kopya yapılmaz, dosyanın kendisi döner.
        """
        if self.kip == KIP_YERINDE:
            return self.cozumle(yol)
        hedef = self.yazma_yolu(yol)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_text(self.oku(yol), encoding="utf-8")
        return hedef

    def farkli_mi(self, yol: str) -> bool:
        """Çıktıdaki hâli orijinalden farklı mı?"""
        try:
            return self.oku(yol) != self.yazma_yolu(yol).read_text(
                encoding="utf-8", errors="replace"
            )
        except (OSError, KodAlaniHatasi):
            return False

    # ------------------------------------------------------------------ #
    # Ortam hazırlığı
    # ------------------------------------------------------------------ #

    def hazirla(self) -> None:
        if not self.kok.is_dir():
            raise KodAlaniHatasi(f"Kaynak dizin yok: {self.kok}")

        if self.kip == KIP_CIKTI:
            if self.cikti_kok is None:
                raise KodAlaniHatasi(
                    "Çıktı dizini ayarlanmamış. '/kod cikti <yol>' ile ayarlayın."
                )
            try:
                self.cikti_kok.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise KodAlaniHatasi(f"Çıktı dizini oluşturulamadı: {exc}") from exc
            # Çıktı dizini kaynağın içinde olmamalı: yoksa üretilen dosyalar
            # bir sonraki işte kaynak sanılır ve çıktı kendini beslemeye başlar.
            kaynak, cikti = self.kok.resolve(), self.cikti_kok.resolve()
            if kaynak == cikti or kaynak in cikti.parents:
                raise KodAlaniHatasi(
                    "Çıktı dizini kaynak dizinin içinde olmamalı "
                    f"({cikti} ⊂ {kaynak}). Ayrı bir yer seçin."
                )
            return

        # yerinde kip
        if not self.git_zorunlu:
            logger.warning("git zorunluluğu kapalı — geri alma garantisi yok.")
            return
        if not self.git_deposu_mu():
            raise KodAlaniHatasi(
                f"{self.kok} bir git deposu değil. 'yerinde' kipte geri alma "
                "güvencesi olmadan düzenleme yapılmaz. 'cikti' kipini kullanın "
                "ya da 'git init' yapın."
            )
        if self.kirli_mi():
            raise KodAlaniHatasi(
                "Çalışma alanında commit'lenmemiş değişiklikler var. Kendi "
                "işinizi riske atmamak için önce onları commit edin."
            )

    # ------------------------------------------------------------------ #
    # git (yalnızca 'yerinde' kipinde kullanılır)
    # ------------------------------------------------------------------ #

    def _git(self, *argumanlar: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(self.kok), *argumanlar],
            capture_output=True,
            text=True,
            timeout=30,
        )

    def git_deposu_mu(self) -> bool:
        try:
            sonuc = self._git("rev-parse", "--is-inside-work-tree")
        except (OSError, subprocess.SubprocessError):
            return False
        return sonuc.returncode == 0 and sonuc.stdout.strip() == "true"

    def kirli_mi(self) -> bool:
        return bool(self._git("status", "--porcelain").stdout.strip())

    def commit_at(self, mesaj: str) -> Optional[str]:
        """Yalnızca 'yerinde' kipinde commit atılır."""
        if self.kip != KIP_YERINDE or not self.git_zorunlu:
            return None
        if not self.git_deposu_mu():
            return None
        self._git("add", "-A")
        if self._git("commit", "-m", mesaj).returncode != 0:
            logger.warning("Commit atılamadı.")
            return None
        kisa = self._git("rev-parse", "--short", "HEAD").stdout.strip()
        logger.info("Commit atıldı: %s", kisa)
        return kisa

    def degisen_dosyalar(self) -> List[str]:
        if self.kip != KIP_YERINDE or not self.git_deposu_mu():
            return []
        return [
            satir[3:].strip()
            for satir in self._git("status", "--porcelain").stdout.splitlines()
            if satir.strip()
        ]
