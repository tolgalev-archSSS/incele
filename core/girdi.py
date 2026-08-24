"""
Girdi Kapısı — gövdeye mesaj giren tek yer (Bölüm 17.3)
--------------------------------------------------------
Bölüm 5 organı "dışarıdan içeriye" diye tanımlar. Slot ise istek
yolundadır: yalnızca kullanıcı mesaj gönderdiğinde çalışır. Bu yüzden
iki tür organ vardır ve ikisi farklı yere bağlanır:

  * Sorulunca bakan organ ("ekranda ne var?") -> slot'a takılır.
  * Sürekli dinleyen organ (mikrofon) -> BURAYA bağlanır, çünkü ortada
    bir istek yokken sinyal üretir; bir turu kendisi başlatabilmelidir.

Terminal, bu kapının ilk sakinidir — yani gövdenin ilk organıdır.

KRİTİK KURAL: sürekli çalışan organ kendi thread'inde çalışır. İstek
yoluna konursa kullanıcı mesaj yazarken organı beklemek zorunda kalır.
Kasma buradan gelir, organ sayısından değil.

DAVRANIŞ: hiçbir organ kayıtlı değilse kapı tamamen devre dışıdır ve
okuma doğrudan terminalden yapılır — yani bugünkü davranış birebir
aynıdır, fazladan tek bir thread bile açılmaz.
"""

from __future__ import annotations

import logging
import queue
import threading
from typing import Callable, List, Optional

logger = logging.getLogger("govde")

# Terminal kapandığında (EOF) kuyruğa konan işaret.
BITTI = object()


class GirdiOrgani:
    """
    Sürekli dinleyen organların temel sınıfı. Kendi thread'ini kendi
    yönetir; `gonder` çağrısıyla gövdeye mesaj bırakır.
    """

    ad: str = "isimsiz"

    def baslat(self, gonder: Callable[[str], None]) -> None:
        """Dinlemeye başla. Bloklamamalı — kendi thread'ini açmalı."""
        raise NotImplementedError

    def durdur(self) -> None:
        """Kapanışta çağrılır. Sessizce ve hızlı dönmeli."""


class GirdiKapisi:
    def __init__(self) -> None:
        self._kuyruk: "queue.Queue" = queue.Queue()
        self._organlar: List[GirdiOrgani] = []
        self._terminal_thread: Optional[threading.Thread] = None
        self._calisiyor = False

    # ------------------------------------------------------------------ #

    def organ_ekle(self, organ: GirdiOrgani) -> None:
        self._organlar.append(organ)
        logger.info("Girdi organı kaydedildi: %s", organ.ad)

    @property
    def bos(self) -> bool:
        """Terminal dışında girdi kaynağı yoksa True."""
        return not self._organlar

    @property
    def organlar(self) -> List[GirdiOrgani]:
        return list(self._organlar)

    # ------------------------------------------------------------------ #

    def baslat(self) -> None:
        if self.bos or self._calisiyor:
            return
        self._calisiyor = True
        for organ in self._organlar:
            try:
                organ.baslat(self._kuyruk.put)
                logger.info("Organ dinlemeye başladı: %s", organ.ad)
            except Exception as exc:  # noqa: BLE001
                # Bir organın patlaması gövdeyi düşürmez.
                logger.error("Organ başlatılamadı (%s): %s", organ.ad, exc)

    def durdur(self) -> None:
        for organ in self._organlar:
            try:
                organ.durdur()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Organ durdurulamadı (%s): %s", organ.ad, exc)
        self._calisiyor = False

    # ------------------------------------------------------------------ #

    def al(self, terminal_oku: Callable[[], str]) -> Optional[str]:
        """
        Bir sonraki mesajı döner. None -> çıkış (EOF / Ctrl+C).

        Organ yoksa doğrudan terminalden okunur; bu, kapı hiç yokmuş gibi
        davranmak demektir ve bugünkü davranışı birebir korur.
        """
        if self.bos:
            return terminal_oku()

        self._terminali_dinle(terminal_oku)

        while True:
            try:
                # Zaman aşımlı bekleme: Ctrl+C ana thread'e ulaşabilsin.
                mesaj = self._kuyruk.get(timeout=0.2)
            except queue.Empty:
                continue
            if mesaj is BITTI:
                return None
            if isinstance(mesaj, str) and mesaj.strip():
                return mesaj

    def _terminali_dinle(self, terminal_oku: Callable[[], str]) -> None:
        """Terminal de bir girdi kaynağıdır; organ varsa o da kuyruğa yazar."""
        if self._terminal_thread and self._terminal_thread.is_alive():
            return

        def dongu() -> None:
            while True:
                try:
                    satir = terminal_oku()
                except (EOFError, KeyboardInterrupt):
                    self._kuyruk.put(BITTI)
                    return
                if satir is None:
                    self._kuyruk.put(BITTI)
                    return
                self._kuyruk.put(satir)

        self._terminal_thread = threading.Thread(
            target=dongu, name="terminal-girdi", daemon=True
        )
        self._terminal_thread.start()


# --------------------------------------------------------------------- #
# Organ kayıt defteri
# --------------------------------------------------------------------- #
# Ayarlarda açılabilen organlar burada tanımlıdır. Bir organ tasarlanmış
# ama henüz kurulmamış olabilir — o zaman değeri None'dır: ayar görünür
# ve açılabilir, organ eklendiği gün otomatik devreye girer.

def _mikrofon():
    """
    İçe aktarma çağrı anına bırakılır: ses kütüphaneleri kurulu
    değilse gövdenin açılışı etkilenmemeli.
    """
    from .organlar.mikrofon import MikrofonOrgani

    return MikrofonOrgani


KAYIT = {
    "mikrofon": _mikrofon,
}


def defterden_organ(ad: str, defter):
    """
    Klasörden taranmış organ. `KAYIT` gövdeyle gelen organları tutar;
    `organlar/` klasörü kullanıcının (ya da modelin) yazdıklarını.
    İkisi birden aranır — model bir organ yazdığında elle kayıt
    gerekmesin diye.
    """
    if defter is None:
        return None
    return defter.organ_bul(ad)


def organ_olustur(ad: str):
    """
    Organ nesnesi döner. Kayıtlı değilse ya da bağımlılıkları eksikse
    None döner ve sebebi loglanır — sessizce çalışmamak yerine.
    """
    uretici = KAYIT.get(ad)
    if uretici is None:
        return None
    try:
        sinif = uretici() if callable(uretici) else uretici
        return sinif()
    except Exception as exc:  # noqa: BLE001
        logger.warning("'%s' organı kurulamadı: %s", ad, exc)
        return None
