"""
`core/logging_setup.py` testleri — önceden bu modülün hiç testi yoktu
(sistem gözden geçirmesinde bulundu, bkz. kararlar.md Bölüm 64).

`logging.getLogger("govde")` global bir singleton — testler onu
bozmadan (diğer testleri etkilemeden) çalışmak için handler listesini
setUp/tearDown'da yedekleyip geri yüklüyor.
"""

import logging
import os
import sys
import tempfile
import unittest
from logging.handlers import RotatingFileHandler
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.logging_setup import (  # noqa: E402
    apply_log_settings,
    log_dosyasi,
    setup_logging,
)


class LoggingSetupTest(unittest.TestCase):
    def setUp(self):
        self.logger = logging.getLogger("govde")
        # Var olan handler'ları ve seviyeyi yedekle — testler bitince
        # gövdenin geri kalan test paketini etkilememeli.
        self._eski_handlers = list(self.logger.handlers)
        self._eski_seviye = self.logger.level
        self.logger.handlers = []
        self._tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        for h in self.logger.handlers:
            h.close()
        self.logger.handlers = self._eski_handlers
        self.logger.setLevel(self._eski_seviye)
        self._tmp.cleanup()

    def test_konsol_ve_dosya_handler_ekler(self):
        log_yolu = Path(self._tmp.name) / "govde.log"
        with patch.dict(os.environ, {"GOVDE_LOG_DOSYASI": str(log_yolu)}):
            logger = setup_logging()

        turler = {type(h) for h in logger.handlers}
        self.assertIn(logging.StreamHandler, turler)
        self.assertTrue(
            any(isinstance(h, RotatingFileHandler) for h in logger.handlers)
        )
        self.assertTrue(log_yolu.exists())

    def test_iki_kez_cagirmak_handler_cogaltmaz(self):
        """
        Modül docstring'inin sözü: "Zaten kurulmuş, tekrar kurma" —
        aksi halde her açılışta log satırları ikiye/üçe katlanırdı.
        """
        log_yolu = Path(self._tmp.name) / "govde.log"
        with patch.dict(os.environ, {"GOVDE_LOG_DOSYASI": str(log_yolu)}):
            setup_logging()
            ilk_sayi = len(self.logger.handlers)
            setup_logging()
            ikinci_sayi = len(self.logger.handlers)

        self.assertEqual(ilk_sayi, ikinci_sayi)

    def test_dosya_yazilamazsa_patlamadan_yalnizca_konsolla_kurulur(self):
        """
        `RotatingFileHandler` açılamazsa (izin/salt-okunur) modül
        docstring'inin sözü: "gövde yine de ayağa kalkmalı." Var
        olmayan bir dizinin İÇİNDEKİ bir dosyaya yazmayı dene — Python
        bunu otomatik oluşturmaz, OSError üretir.
        """
        imkansiz_yol = Path(self._tmp.name) / "olmayan_alt_dizin" / "iki" / "govde.log"
        with patch.dict(os.environ, {"GOVDE_LOG_DOSYASI": str(imkansiz_yol)}):
            logger = setup_logging()  # patlamamalı

        self.assertTrue(
            any(isinstance(h, logging.StreamHandler) for h in logger.handlers)
        )
        self.assertFalse(
            any(isinstance(h, RotatingFileHandler) for h in logger.handlers)
        )

    def test_log_dosyasi_ortam_degiskeninden_okunur(self):
        ozel_yol = Path(self._tmp.name) / "ozel.log"
        with patch.dict(os.environ, {"GOVDE_LOG_DOSYASI": str(ozel_yol)}):
            self.assertEqual(log_dosyasi(), ozel_yol)

    def test_apply_log_settings_donme_ayarlarini_gunceller(self):
        log_yolu = Path(self._tmp.name) / "govde.log"
        with patch.dict(os.environ, {"GOVDE_LOG_DOSYASI": str(log_yolu)}):
            setup_logging(max_bytes=1000, backup_count=1)
            apply_log_settings(max_bytes=99999, backup_count=7)

        dosya_handler = next(
            h for h in self.logger.handlers if isinstance(h, RotatingFileHandler)
        )
        self.assertEqual(dosya_handler.maxBytes, 99999)
        self.assertEqual(dosya_handler.backupCount, 7)


if __name__ == "__main__":
    unittest.main()
