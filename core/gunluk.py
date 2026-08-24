"""
Oturum Günlüğü
---------------
Her açılışta yeni bir dosya: `gunluk/YYYY-AA-GG_SSDD.md`. Oturumda olan
her hareket saatiyle yazılır. Kapanışta dosya kapanır ve bir daha
dokunulmaz — geriye dönük, değişmeyen bir kayıt.

`govde.log`'dan farkı ne
-------------------------
`govde.log` teknik kayıttır: döngüsel (eskiyi siler), tek dosya,
geliştirici için. Günlük ise oturum kaydıdır: kalıcı, oturum başına bir
dosya, insan için. Birinde "hangi fonksiyon ne dedi" yazar, diğerinde
"ne oldu" yazar.

Neden kalıcı hafızadan ayrı
----------------------------
`hafiza/` proje bazlı ve ÖZETtir — modele geri beslenir, o yüzden kısa
tutulur. Günlük ise ham ve tamdır, modele hiç gitmez. İkisini
karıştırmak, özeti şişirip bağlamı taşırırdı.

Günlük yazımı hiçbir koşulda gövdeyi düşürmez: disk dolsa, izin
olmasa bile hata yutulur ve çalışma sürer. Bir kayıt aracının kaydettiği
şeyi bozması kabul edilemez.
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("govde")

AZAMI_SATIR = 4000  # tek girdide saklanacak azami karakter


class Gunluk:
    def __init__(self, dizin: Path, baslik: str = "Gövde Oturumu", akis=None):
        self.dizin = Path(dizin)
        self.baslangic = datetime.now()
        self.yol: Optional[Path] = None
        self._kilit = threading.Lock()
        self._acik = False
        self._sayac = 0
        # Olay akışı: aynı sinyaller arayüze de gider. Ayrı bir kaynak
        # kurmak yerine günlüğe bağlandı — ikisi asla ayrışmasın.
        self._akis = akis
        self._baslat(baslik)

    # ------------------------------------------------------------------ #

    def _baslat(self, baslik: str) -> None:
        try:
            self.dizin.mkdir(parents=True, exist_ok=True)
            ad = self.baslangic.strftime("%Y-%m-%d_%H%M")
            yol = self.dizin / f"{ad}.md"
            # Aynı dakikada ikinci açılış olursa üzerine yazma.
            sayac = 2
            while yol.exists():
                yol = self.dizin / f"{ad}_{sayac}.md"
                sayac += 1
            yol.write_text(
                f"# {baslik}\n\n"
                f"Başlangıç: {self.baslangic.strftime('%d.%m.%Y %H:%M:%S')}\n\n"
                "---\n\n",
                encoding="utf-8",
            )
            self.yol = yol
            self._acik = True
            logger.info("Oturum günlüğü: %s", yol)
        except OSError as exc:
            logger.warning("Oturum günlüğü açılamadı (%s) — kayıt tutulmayacak.", exc)
            self._acik = False

    def _yaz(self, satir: str) -> None:
        if not self._acik or self.yol is None:
            return
        try:
            with self._kilit:
                with open(self.yol, "a", encoding="utf-8") as f:
                    f.write(satir)
                self._sayac += 1
        except OSError as exc:  # pragma: no cover
            logger.warning("Günlüğe yazılamadı: %s", exc)
            self._acik = False

    def _akisa(self, tur: str, metin: str, sure: float = 0.0) -> None:
        """Akışa yazmak günlüğü etkilemez: biri patlarsa diğeri sürer."""
        if self._akis is None:
            return
        try:
            self._akis.ekle(tur, metin, sure)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Olay akışına yazılamadı: %s", exc)

    @staticmethod
    def _saat() -> str:
        return datetime.now().strftime("%H:%M:%S")

    @staticmethod
    def _kirp(metin: str) -> str:
        metin = (metin or "").rstrip()
        if len(metin) <= AZAMI_SATIR:
            return metin
        return metin[:AZAMI_SATIR] + f"\n… (+{len(metin) - AZAMI_SATIR} karakter)"

    # ------------------------------------------------------------------ #
    # Olay türleri
    # ------------------------------------------------------------------ #

    def kullanici(self, metin: str) -> None:
        self._yaz(f"**{self._saat()} · siz**\n\n{self._kirp(metin)}\n\n")
        self._akisa("siz", metin)

    def govde(self, metin: str) -> None:
        self._yaz(f"**{self._saat()} · gövde**\n\n{self._kirp(metin)}\n\n")
        self._akisa("govde", metin)

    def komut(self, metin: str) -> None:
        self._yaz(f"`{self._saat()}` · komut: `{metin}`\n\n")
        self._akisa("bilgi", f"komut: {metin}")

    def olay(self, metin: str) -> None:
        """Node çalıştı, plan kuruldu, model değişti gibi ara hareketler."""
        self._yaz(f"`{self._saat()}` · {metin}\n\n")
        self._akisa("bilgi", metin)

    def adim(self, metin: str, sure: float = 0.0) -> None:
        """
        Ara aşama, süresiyle. Sürenin kaydedilmesi kasıtlı: bir işin
        nerede yavaşladığı ancak böyle görülür.
        """
        ek = f" _({sure:.1f} sn)_" if sure else ""
        self._yaz(f"`{self._saat()}` · → {metin}{ek}\n\n")
        self._akisa("adim", metin, sure)

    def hata(self, metin: str) -> None:
        self._yaz(f"`{self._saat()}` · **HATA:** {self._kirp(metin)}\n\n")
        self._akisa("hata", metin)

    def bolum(self, baslik: str) -> None:
        self._yaz(f"\n## {baslik}\n\n")

    # ------------------------------------------------------------------ #

    def kapat(self, not_metni: str = "") -> None:
        if not self._acik:
            return
        sure = datetime.now() - self.baslangic
        dakika = int(sure.total_seconds() // 60)
        saniye = int(sure.total_seconds() % 60)
        self._yaz(
            "\n---\n\n"
            f"Bitiş: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')} "
            f"(süre {dakika} dk {saniye} sn, {self._sayac} kayıt)\n"
            + (f"\n{not_metni}\n" if not_metni else "")
        )
        self._acik = False

    @property
    def acik(self) -> bool:
        return self._acik
