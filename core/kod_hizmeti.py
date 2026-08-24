"""
Kod Hizmeti — Node'a verilen kod düzenleme yetkisi
--------------------------------------------------
`NodeBaglam` kasıtlı olarak dardı: yalnızca `modele_sor`. Kural şuydu —
yeni bir yetki ancak GERÇEK bir Node ihtiyaç duyduğunda eklenir. Kod
yazan Node ilk böyle Node'dur, dolayısıyla bağlam bir alan kadar
genişletilmiştir: `baglam.kod`.

Bu hizmet üç şeyi bir arada tutar:
  1. Güvenlik sınırı (KodAlani): nereye yazılabilir, git durumu.
  2. Uygulayıcı (Kodlayici): işi fiilen yapan — kendi halimiz ya da aider.
  3. Commit: yalnızca 'yerinde' kipinde, tek bir yerden atılır.
     'cikti' kipinde commit yoktur — orijinal hiç değişmediği için
     geri alacak bir şey de yoktur.

Commit'in tek yerden atılması bilinçlidir: aider kendi commit'ini
atabilirdi (`--no-auto-commits` ile kapattık), ama o zaman geri alma
noktası uygulayıcıya göre değişirdi. Kullanıcı hangi uygulayıcının
çalıştığını bilmek zorunda kalmasın.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from .kod_alani import KodAlani
from .kodlayicilar import KodIstegi, olustur

logger = logging.getLogger("govde")


@dataclass
class KodDuzenlemeSonucu:
    degisen: List[str] = field(default_factory=list)
    ozet: str = ""
    commit: Optional[str] = None
    cikti_klasoru: Optional[str] = None


class KodHizmeti:
    def __init__(
        self,
        alan: Optional[KodAlani],
        kodlayici_adi: str = "ici",
        agir_model: Optional[str] = None,
        ollama_host: str = "",
    ):
        self.alan = alan
        self.kodlayici_adi = kodlayici_adi
        self.agir_model = agir_model
        self.ollama_host = ollama_host

    def duzenle(
        self,
        istek: str,
        dosyalar: List[str],
        modele_sor: Callable[[str], str],
    ) -> KodDuzenlemeSonucu:
        if self.alan is None:
            raise RuntimeError("Kod dizini ayarlanmamış.")

        # Ortam geri alınabilir mi? (git deposu, temiz çalışma alanı)
        self.alan.hazirla()

        kodlayici = olustur(self.kodlayici_adi)
        talep = KodIstegi(
            istek=istek, dosyalar=dosyalar, alan=self.alan, modele_sor=modele_sor
        )
        # aider'ın ihtiyaç duyduğu ek bilgiler; iç kodlayıcı görmezden gelir.
        talep.model = self.agir_model
        talep.ollama_host = self.ollama_host

        logger.info("Kod düzenleme başlıyor (%s): %s", kodlayici.ad, dosyalar)
        sonuc = kodlayici.duzenle(talep)

        commit = None
        klasor = None
        if sonuc.degisen:
            commit = self.alan.commit_at(f"gövde: {istek.strip()[:60]}")
            if getattr(self.alan, "kip", "cikti") != "yerinde":
                klasor = str(self.alan.calisma_kok())
        return KodDuzenlemeSonucu(
            degisen=sonuc.degisen,
            ozet=sonuc.ozet,
            commit=commit,
            cikti_klasoru=klasor,
        )
