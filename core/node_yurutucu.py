"""
Node Yürütücüsü — çalışma anında kuşatma
------------------------------------------
Denetim bulgusu B-01: Node denemesi ayrı süreçte yapılıyordu ama KURULU
bir Node çalışırken zaman aşımı yoktu. Sonsuz döngü içeren bir Node
gövdeyi kilitliyordu — kötü niyet gerekmez, bir döngü hatası yeter.

Bu modül Node'u ayrı süreçte, zaman aşımıyla çalıştırır.

BU BİR KUM HAVUZU DEĞİLDİR. Ayrı süreç = kuşatma: takılan kod
öldürülebilir, çöken kod gövdeyi düşürmez. Ama kod hâlâ kullanıcının
yetkileriyle çalışır. Gerçek yalıtım işletim sistemi seviyesinde bir iş.

KÖPRÜ
-----
Node `baglam.modele_sor()` çağırabilir; model istemcisi ana süreçte
yaşar. Alt süreç isteği stdout'a yazar, burası modele sorup cevabı
geri yazar (bkz. `core/_yurutucu.py`).

KAPALIYKEN
----------
`config.yaml -> node.ayri_surec: false` ise Node doğrudan bu süreçte
çağrılır — hızlıdır ama zaman aşımı yoktur. Ayrı süreç her çağrıya
50-200 ms ekler; küçük ve güvenilen Node'larla çalışan biri bunu
kapatmak isteyebilir.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger("govde")

YURUTUCU_YOLU = Path(__file__).resolve().parent / "_yurutucu.py"
VARSAYILAN_ZAMAN_ASIMI = 120


@dataclass
class YurutmeSonucu:
    gecti: bool = False
    cikti: str = ""
    hata: str = ""
    hata_turu: str = ""        # yukleme | node_hatasi | beklenmedik |
                               # sozlesme | zaman_asimi | yeniden_planla
    sure: float = 0.0


class NodeYurutucu:
    def __init__(
        self,
        proje_kok: Path,
        model_client=None,
        kod_hizmeti=None,
        zaman_asimi: int = VARSAYILAN_ZAMAN_ASIMI,
    ):
        self.proje_kok = Path(proje_kok)
        self.model_client = model_client
        self.kod_hizmeti = kod_hizmeti
        self.zaman_asimi = zaman_asimi

    # ------------------------------------------------------------------ #

    def calistir(
        self,
        node,
        node_yolu: Path,
        metin: str = "",
        parametreler: Optional[dict] = None,
        proje: Optional[str] = None,
    ) -> YurutmeSonucu:
        import time

        istek = json.dumps(
            {
                "node_yolu": str(node_yolu),
                "node_adi": getattr(node, "ad", ""),
                "metin": metin,
                "parametreler": parametreler or {},
                "kod_var": self.kod_hizmeti is not None,
                "proje": proje,
            }
        )
        agirlik = getattr(node, "agirlik", "hafif")
        basla = time.time()

        try:
            surec = subprocess.Popen(
                [sys.executable, str(YURUTUCU_YOLU), istek],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=str(self.proje_kok),
            )
        except OSError as exc:
            return YurutmeSonucu(
                hata=f"Node süreci başlatılamadı: {exc}", hata_turu="beklenmedik"
            )

        zaman_asti = threading.Event()
        zamanlayici = threading.Timer(self.zaman_asimi, self._oldur, [surec, zaman_asti])
        zamanlayici.start()
        try:
            sonuc = self._konus(surec, agirlik)
        finally:
            zamanlayici.cancel()
            self._temizle(surec)

        sonuc.sure = time.time() - basla
        if zaman_asti.is_set():
            return YurutmeSonucu(
                hata=(
                    f"'{getattr(node, 'ad', '?')}' {self.zaman_asimi} saniyede "
                    "bitmedi ve durduruldu (sonsuz döngü ya da süresiz bekleme "
                    "olabilir)"
                ),
                hata_turu="zaman_asimi",
                sure=sonuc.sure,
            )
        return sonuc

    # ------------------------------------------------------------------ #

    def _konus(self, surec, agirlik: str) -> YurutmeSonucu:
        """Alt süreçle satır satır konuşur; model isteklerini karşılar."""
        while True:
            satir = surec.stdout.readline()
            if not satir:
                hata = (surec.stderr.read() or "").strip()
                return YurutmeSonucu(
                    hata=f"Node süreci beklenmedik şekilde kapandı: {hata[:300]}",
                    hata_turu="beklenmedik",
                )

            try:
                mesaj = json.loads(satir)
            except ValueError:
                logger.warning("Yürütücüden çözümlenemeyen satır: %r", satir[:120])
                continue

            tur = mesaj.get("tur")

            if tur == "bitti":
                return YurutmeSonucu(
                    gecti=bool(mesaj.get("gecti")),
                    cikti=str(mesaj.get("cikti", "")),
                    hata=str(mesaj.get("hata", "")),
                    hata_turu=str(mesaj.get("hata_turu", "")),
                )

            if tur == "model":
                self._cevapla(
                    surec,
                    lambda p, a, _m=mesaj: self._modele_sor(p, a, _m.get("resimler")),
                    mesaj.get("prompt", ""),
                    agirlik,
                )
                continue

            if tur == "kod":
                self._cevapla(surec, self._kod_cagir, mesaj, None)
                continue

            logger.warning("Yürütücüden bilinmeyen mesaj türü: %r", tur)

    def _cevapla(self, surec, islev, veri, ek) -> None:
        try:
            sonuc = islev(veri, ek) if ek is not None else islev(veri)
            cevap = sonuc if isinstance(sonuc, dict) else {"cevap": sonuc}
        except Exception as exc:  # noqa: BLE001
            cevap = {"hata": str(exc)}
        try:
            surec.stdin.write(json.dumps(cevap, ensure_ascii=False) + "\n")
            surec.stdin.flush()
        except (BrokenPipeError, ValueError):
            pass

    def _modele_sor(self, prompt: str, agirlik: str, resimler=None) -> str:
        if self.model_client is None:
            raise RuntimeError("model istemcisi yok")
        if resimler:
            return self.model_client.gorsel_sor(prompt, resimler, agirlik=agirlik)
        return self.model_client.send(
            [{"role": "user", "content": prompt}], agirlik=agirlik
        )

    def _kod_cagir(self, mesaj: dict) -> dict:
        if self.kod_hizmeti is None:
            raise RuntimeError("kod yetkisi yok")
        eylem = mesaj.get("eylem", "")
        islev = getattr(self.kod_hizmeti, eylem, None)
        if not callable(islev):
            raise RuntimeError(f"kod alanında '{eylem}' diye bir eylem yok")
        return {"sonuc": islev(*(mesaj.get("args") or []), **(mesaj.get("kwargs") or {}))}

    @staticmethod
    def _oldur(surec, bayrak: threading.Event) -> None:
        bayrak.set()
        try:
            surec.kill()
        except Exception as exc:  # noqa: BLE001
            # Süreç zaten ölmüş olabilir; öldürme hatası önemsizdir.
            logger.debug("Node süreci öldürülemedi (zaten ölmüş olabilir): %s", exc)

    @staticmethod
    def _temizle(surec) -> None:
        for boru in (surec.stdin, surec.stdout, surec.stderr):
            try:
                if boru is not None:
                    boru.close()
            except Exception:  # noqa: BLE001
                pass
        try:
            surec.wait(timeout=5)
        except Exception:  # noqa: BLE001
            pass
