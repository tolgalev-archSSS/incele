"""
Bootstrap testleri — bağlantıların gerçekten kurulduğunu doğrular.

NEDEN VAR
---------
Node yürütücüsü eklenirken `bootstrap()` içinde yanlış yere bağlandı
(`Pipeline`'a gitti, üstelik değişken orada henüz tanımlı değildi) ve
291 testin hiçbiri bunu yakalamadı — çünkü hiçbiri `bootstrap()`
çağırmıyordu. Hata ancak gerçekten çalıştırınca göründü.

Bu dosya o boşluğu kapatır: bileşenlerin var olduğunu değil,
BİRBİRİNE BAĞLANDIĞINI sınar.

Model sunucusu taklit edilir; gerçek Ollama gerekmez.
"""

import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bootstrap as bootstrap_modulu  # noqa: E402


class SahteOllama(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        govde = json.dumps(
            {"models": [{"name": "hafif-model"}, {"name": "agir-model"}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def do_POST(self):
        uzunluk = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(uzunluk)
        govde = json.dumps(
            {"message": {"content": "sahte cevap"}, "done": True}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)


class TestBootstrap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucu = HTTPServer(("127.0.0.1", 0), SahteOllama)
        cls.port = cls.sunucu.server_port
        cls.thread = threading.Thread(target=cls.sunucu.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.shutdown()
        cls.sunucu.server_close()

    def _kur(self):
        """
        bootstrap()'ı çalıştırır ama kullanıcı döngüsüne girmez:
        IOInterface.run() yerine nesneyi yakalar.
        """
        yakalanan = {}

        def sahte_run(kendisi):
            yakalanan["io"] = kendisi

        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            "os.environ",
            {
                "OLLAMA_HOST": f"http://127.0.0.1:{self.port}",
                "GOVDE_MEMORY_DIR": tmp,
                # Testler proje klasörüne günlük bırakmasın.
                "GOVDE_GUNLUK_DIR": str(Path(tmp) / "gunluk"),
                "GOVDE_LOG_DOSYASI": str(Path(tmp) / "govde.log"),
            },
        ), patch("core.io_interface.IOInterface.run", sahte_run):
            bootstrap_modulu.bootstrap()
        return yakalanan.get("io")

    # ------------------------------------------------------------------ #

    def test_bootstrap_completes_without_error(self):
        self.assertIsNotNone(self._kur(), "bootstrap kullanıcı arayüzüne ulaşmalı")

    def test_every_component_reaches_the_interface(self):
        io = self._kur()
        for alan in (
            "pipeline",
            "session_memory",
            "persistent_memory",
            "config",
            "node_defteri",
            "node_yazar",
            "node_paketleyici",
            "uretim_hatti",
            "gunluk",
            "tetik_defteri",
        ):
            self.assertIsNotNone(getattr(io, alan, None), f"{alan} bağlanmamış")

    def test_node_executor_is_wired(self):
        """Tam olarak kaçırılan hata: yürütücü yanlış yere bağlanmıştı."""
        io = self._kur()
        self.assertIsNotNone(
            getattr(io, "node_yurutucu", None), "node_yurutucu IOInterface'e ulaşmadı"
        )

    def test_dispatcher_is_plugged_into_the_slot(self):
        io = self._kur()
        adlar = [getattr(h, "name", "") for h in io.pipeline.slot_handlers]
        self.assertIn("dispatcher", adlar, "Dispatcher slot'a takılmamış")

    def test_dispatcher_got_the_executor(self):
        """Yürütücü Dispatcher'a da ulaşmalı, yoksa kuşatma çalışmaz."""
        io = self._kur()
        dispatcher = next(
            h for h in io.pipeline.slot_handlers if getattr(h, "name", "") == "dispatcher"
        )
        self.assertIsNotNone(dispatcher.yurutucu)

    def test_pipeline_has_the_journal(self):
        io = self._kur()
        self.assertIsNotNone(io.pipeline.gunluk)
        self.assertIs(io.pipeline.gunluk, io.gunluk)

    def test_nodes_are_discovered_from_both_folders(self):
        io = self._kur()
        adlar = {n.ad for n in io.node_defteri.nodelar}
        self.assertIn("dosya_oku", adlar)
        self.assertIn("metin_ozetle", adlar)

    def test_installed_nodes_have_priority(self):
        """Çakışmada kurulu kazanmalı (B-07) — tarama sırası bunu sağlar."""
        io = self._kur()
        self.assertEqual(io.node_defteri.cakismalar, [])

    def test_reference_nodes_appear_in_menus(self):
        io = self._kur()
        from core.parametre import menuleri_coz

        menulu = [n.ad for n in io.node_defteri.nodelar if menuleri_coz(n.menu)]
        self.assertTrue(menulu, "hiçbir Node menüde görünmüyor")

    def test_journal_file_is_created(self):
        io = self._kur()
        self.assertTrue(io.gunluk.acik)
        # Dosyanın kendisi geçici klasörle birlikte silindi; adının
        # tarih-saat biçiminde olduğunu ve doğru yere yazıldığını
        # doğrulamak yeterli (içeriği test_arayuz sınıyor).
        self.assertRegex(io.gunluk.yol.name, r"^\d{4}-\d{2}-\d{2}_\d{4}(_\d+)?\.md$")
        io.gunluk.kapat()

    def test_log_does_not_litter_the_project_folder(self):
        """govde.log da proje klasörüne düşmemeli."""
        from core.config import PROJECT_ROOT

        # Önceden var olan bir log testi kırmamalı: sınanan şey, testin
        # dosyayı OLUŞTURUP OLUŞTURMADIĞI.
        log = PROJECT_ROOT / "govde.log"
        vardi = log.exists()
        onceki = log.stat().st_mtime if vardi else 0

        self._kur()

        if not vardi:
            self.assertFalse(log.exists(), "testler proje klasörüne log bıraktı")
        else:
            self.assertEqual(
                log.stat().st_mtime, onceki, "testler mevcut loga yazdı"
            )

    def test_journal_does_not_litter_the_project_folder(self):
        """Testler çalışma alanını kirletmemeli."""
        from core.config import PROJECT_ROOT

        io = self._kur()
        self.assertNotIn(
            str(PROJECT_ROOT / "gunluk"), str(io.gunluk.yol),
            "günlük proje klasörüne yazılmış",
        )
        io.gunluk.kapat()


if __name__ == "__main__":
    unittest.main()
