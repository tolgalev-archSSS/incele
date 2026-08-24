"""
`core/health_check.py` testleri — önceden bu modülün hiç testi yoktu
(sistem gözden geçirmesinde bulundu, bkz. kararlar.md Bölüm 64).

Gerçek bir sağlayıcıya bağlanmıyor; `saglayici` sahte, yalnızca
`saglik_kontrolu()`, `modeller()`, `ad` sözleşmesini uyguluyor.
"""

import sys
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.error_handling import HealthCheckError  # noqa: E402
from core.health_check import check_model_health  # noqa: E402


class SahteConfig:
    def __init__(self, hafif="qwen2.5-coder:14b", agir=None, host="http://localhost:11434"):
        self.hafif_model = hafif
        self.agir_model = agir
        self.ollama_host = host


class SahteSaglayici:
    def __init__(self, kurulu=None, kontrol_patlasin=False, liste_patlasin=False):
        self.ad = "sahte-motor"
        self._kurulu = kurulu or []
        self._kontrol_patlasin = kontrol_patlasin
        self._liste_patlasin = liste_patlasin

    def saglik_kontrolu(self):
        if self._kontrol_patlasin:
            raise ConnectionError("bağlantı reddedildi")

    def modeller(self):
        if self._liste_patlasin:
            raise RuntimeError("model listesi alınamadı")
        return list(self._kurulu)


class HealthCheckTest(unittest.TestCase):
    def test_erisim_ve_model_varsa_sessizce_gecer(self):
        config = SahteConfig(hafif="qwen2.5-coder:14b", agir="qwen3-coder:30b")
        saglayici = SahteSaglayici(kurulu=["qwen2.5-coder:14b", "qwen3-coder:30b"])

        with patch("builtins.print") as sahte_print:
            check_model_health(config, saglayici)  # patlamamalı
            sahte_print.assert_not_called()  # eksik yoksa UYARI basılmaz

    def test_saglayiciya_erisilemezse_HealthCheckError(self):
        """
        `guarded` dekoratörü ham istisnayı (ConnectionError) YUTMAMALI —
        HealthCheckError'a çevirip yeniden fırlatmalı. Adım adı mesajda
        olmalı ki hangi adımda patladığı belli olsun.
        """
        config = SahteConfig()
        saglayici = SahteSaglayici(kontrol_patlasin=True)

        with self.assertRaises(HealthCheckError) as ctx:
            check_model_health(config, saglayici)

        self.assertIn("Sağlık Kontrolü", str(ctx.exception))
        self.assertIn("bağlantı reddedildi", str(ctx.exception))

    def test_model_listesi_alinamazsa_engellemez(self):
        """
        `modeller()` başarısız olursa bu ENGELLEYİCİ DEĞİL (modül
        docstring'i) — check_model_health yine de patlamadan döner.
        """
        config = SahteConfig()
        saglayici = SahteSaglayici(liste_patlasin=True)

        check_model_health(config, saglayici)  # istisna fırlatmamalı

    def test_eksik_model_uyari_basar_ama_patlamaz(self):
        config = SahteConfig(hafif="qwen2.5-coder:14b", agir="qwen3-coder:30b")
        saglayici = SahteSaglayici(kurulu=["llama3:latest"])  # ikisi de eksik

        cikti = StringIO()
        with patch("sys.stdout", cikti):
            check_model_health(config, saglayici)  # patlamamalı, sadece uyarır

        metin = cikti.getvalue()
        self.assertIn("UYARI", metin)
        self.assertIn("qwen2.5-coder:14b", metin)
        self.assertIn("qwen3-coder:30b", metin)
        self.assertIn("llama3:latest", metin)  # kurulu olanlar da gösterilmeli

    def test_hic_model_kurulu_degilse_ayri_mesaj(self):
        config = SahteConfig(hafif="qwen2.5-coder:14b")
        saglayici = SahteSaglayici(kurulu=[])

        cikti = StringIO()
        with patch("sys.stdout", cikti):
            check_model_health(config, saglayici)

        self.assertIn("Motorda hiç model yok", cikti.getvalue())

    def test_etiket_onek_eslesmesi_yanlis_pozitif_uretmez(self):
        """
        `ad="qwen2.5-coder:14b"` iken kurulu listede yalnızca farklı bir
        etiketle (`:latest`) aynı taban varsa, bu EŞLEŞME sayılmalı —
        aksi halde her farklı etiket sürümünde sahte uyarı basılırdı.
        """
        config = SahteConfig(hafif="qwen2.5-coder:14b", agir=None)
        saglayici = SahteSaglayici(kurulu=["qwen2.5-coder:latest"])

        with patch("builtins.print") as sahte_print:
            check_model_health(config, saglayici)
            sahte_print.assert_not_called()

    def test_agir_bos_ise_kontrol_edilmez(self):
        config = SahteConfig(hafif="qwen2.5-coder:14b", agir=None)
        saglayici = SahteSaglayici(kurulu=["qwen2.5-coder:14b"])

        with patch("builtins.print") as sahte_print:
            check_model_health(config, saglayici)
            sahte_print.assert_not_called()


if __name__ == "__main__":
    unittest.main()
