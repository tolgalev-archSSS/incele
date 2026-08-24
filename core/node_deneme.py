"""
Node Denemesi — "yazdım" ile "çalışıyor" arasındaki fark
---------------------------------------------------------
Statik denetim "bu dosya Python mı, alanları tam mı" der. "Bu iş görüyor
mu" demez. Bu modül onu söyler.

AYRI SÜREÇ — neden zorunlu
---------------------------
Denetim bulgusu B-01: sonsuz döngü içeren bir Node statik denetimden
geçiyor, deftere kaydoluyor ve çağrıldığında süreci kilitliyor. Kendi
sürecimize import edersek deneme aracının kendisi sistemi durdurur.

Bu bir KUM HAVUZU DEĞİLDİR. Ayrı süreç + zaman aşımı = kuşatma:
takılan kod öldürülebilir, çöken kod gövdeyi düşürmez. Ama kod hâlâ
kullanıcının yetkileriyle çalışır. Gerçek yalıtım işletim sistemi
seviyesinde bir iş ve bu aşamanın kapsamı dışında.

KADEMELİ — neden bu sıra
-------------------------
Her kademe bir öncekinden pahalı. Ucuz olan önce çalışır, erken eler:

  1. yukle       Import ediliyor mu, sınıf örneklenebiliyor mu?
                 Patlıyorsa Node ölüdür, devamına bakmaya gerek yok.
  2. bos_girdi   Eksik parametreyle çağrılınca ANLAŞILIR bir NodeHatasi
                 mı veriyor, yoksa yığın izi mi döküyor?
                 Gerçek girdi olmadan yapılabilecek en değerli test.
  3. sahte_model `modele_sor` sabit cevap döndürsün: Node baştan sona
                 yürüyor mu?
  4. gercek      Kullanıcının verdiği örnek girdiyle. Bu olmadan
                 "çalışıyor" denmez.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("govde")

VARSAYILAN_ZAMAN_ASIMI = 30
SAHTE_MODEL_CEVABI = "(sahte model cevabı)"
AZAMI_CIKTI = 20_000

KOSUCU_YOLU = Path(__file__).resolve().parent / "_deneme_kosucu.py"


@dataclass
class KademeSonucu:
    ad: str
    gecti: bool
    mesaj: str = ""
    cikti: str = ""
    sure: float = 0.0


@dataclass
class DenemeRaporu:
    kademeler: List[KademeSonucu] = field(default_factory=list)
    node_adi: str = ""

    @property
    def gecti(self) -> bool:
        return bool(self.kademeler) and all(k.gecti for k in self.kademeler)

    @property
    def ilk_hata(self) -> Optional[KademeSonucu]:
        for k in self.kademeler:
            if not k.gecti:
                return k
        return None

    def ozet(self) -> str:
        satirlar = []
        for k in self.kademeler:
            isaret = "+" if k.gecti else "-"
            satirlar.append(f"  {isaret} {k.ad}: {k.mesaj}")
        return "\n".join(satirlar)


class NodeDenemesi:
    def __init__(
        self,
        proje_kok: Path,
        zaman_asimi: int = VARSAYILAN_ZAMAN_ASIMI,
    ):
        self.proje_kok = Path(proje_kok)
        self.zaman_asimi = zaman_asimi

    def dene(
        self,
        node_yolu: Path,
        ornek_parametreler: Optional[Dict[str, str]] = None,
    ) -> DenemeRaporu:
        rapor = DenemeRaporu()

        for kademe in ("yukle", "bos_girdi", "sahte_model"):
            # Gerçek örnek varsa sahte_model kademesinde de kullan:
            # uydurma değerle test etmek, girdisini doğrulayan Node'u
            # haksız yere düşürür.
            girdi = ornek_parametreler if kademe == "sahte_model" else {}
            sonuc = self._kademe(node_yolu, kademe, girdi or {})
            rapor.kademeler.append(sonuc)
            if not sonuc.gecti:
                return rapor  # erken çık: sonraki kademeler anlamsız
            if kademe == "yukle" and sonuc.cikti:
                rapor.node_adi = sonuc.cikti

        if ornek_parametreler:
            rapor.kademeler.append(
                self._kademe(node_yolu, "gercek", ornek_parametreler)
            )
        return rapor

    # ------------------------------------------------------------------ #

    def _kademe(
        self, node_yolu: Path, kademe: str, parametreler: Dict[str, str]
    ) -> KademeSonucu:
        istek = json.dumps(
            {
                "node_yolu": str(node_yolu),
                "kademe": kademe,
                "parametreler": parametreler,
                "sahte_cevap": SAHTE_MODEL_CEVABI,
            }
        )
        try:
            sonuc = subprocess.run(
                [sys.executable, str(KOSUCU_YOLU), istek],
                capture_output=True,
                text=True,
                timeout=self.zaman_asimi,
                cwd=str(self.proje_kok),
            )
        except subprocess.TimeoutExpired:
            return KademeSonucu(
                ad=kademe,
                gecti=False,
                mesaj=(
                    f"{self.zaman_asimi} saniyede bitmedi — sonsuz döngü ya da "
                    "süresiz bekleme olabilir"
                ),
            )
        except OSError as exc:
            return KademeSonucu(
                ad=kademe, gecti=False, mesaj=f"deneme başlatılamadı: {exc}"
            )

        try:
            veri = json.loads(sonuc.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            hata = (sonuc.stderr or sonuc.stdout or "").strip()
            return KademeSonucu(
                ad=kademe,
                gecti=False,
                mesaj=f"deneme çıktısı okunamadı: {hata[:300]}",
            )

        return KademeSonucu(
            ad=kademe,
            gecti=bool(veri.get("gecti")),
            mesaj=str(veri.get("mesaj", ""))[:500],
            cikti=str(veri.get("cikti", ""))[:AZAMI_CIKTI],
            sure=float(veri.get("sure", 0.0)),
        )
