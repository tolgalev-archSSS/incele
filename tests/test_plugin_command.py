"""
`/plugin` terminal komutu testleri — Bölüm 69.

Plugin'ler menüden (Bölüm 58) ve sohbetten (`tetik_ifadesi` doluysa,
Dispatcher) zaten çalışabiliyordu. Ama `tetik_ifadesi` boş bırakılmış
(yalnızca menüden çalışsın diye tasarlanmış) bir plugin, tarayıcı
arayüzü açılmamış bir terminal oturumunda hiç ulaşılamazdı — bu komut
o boşluğu kapatıyor.
"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.io_interface import IOInterface  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.parca_defteri import ParcaDefteri, PluginKaydi  # noqa: E402
from core.persistent_memory import PersistentMemory  # noqa: E402
from core.pipeline import Pipeline  # noqa: E402
from core.plugin import Plugin  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402


class SahteModel:
    def send(self, messages, on_token=None, agirlik="hafif"):
        return "sahte cevap"


def plugin_yap(ad, calistir, **alanlar):
    temel = dict(
        ad=ad,
        baslik=ad,
        aciklama=f"{ad} açıklaması",
        gerekli_nodelar=[],
        parametreler={},
        calistir=calistir,
    )
    temel.update(alanlar)
    return type("P", (Plugin,), temel)()


def make_io(tmp):
    pm = PersistentMemory(base_dir=tmp)
    pm.bootstrap()
    sm = SessionMemory(system_prompt="sistem")
    pipe = Pipeline(model_client=SahteModel(), session_memory=sm)
    io_iface = IOInterface(pipeline=pipe, session_memory=sm, persistent_memory=pm)
    io_iface.node_defteri = NodeDefteri()
    io_iface.parca_defteri = ParcaDefteri()
    return io_iface


class PluginKomutuTest(unittest.TestCase):
    def test_hic_plugin_yoksa_net_mesaj(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin")
            self.assertIn("kurulu plugin yok", buf.getvalue())

    def test_liste_kurulu_pluginleri_gosterir(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            p = plugin_yap("selamlayici", lambda self, g, b: "merhaba")
            io_iface.parca_defteri.pluginler["selamlayici"] = PluginKaydi(
                ad="selamlayici", plugin=p, yol="test", eksik_nodelar=[]
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin")

            self.assertIn("selamlayici", buf.getvalue())

    def test_liste_eksik_bagimliligi_gosterir(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            p = plugin_yap("eksik_olan", lambda self, g, b: "hiç çalışmamalı")
            io_iface.parca_defteri.pluginler["eksik_olan"] = PluginKaydi(
                ad="eksik_olan", plugin=p, yol="test", eksik_nodelar=["olmayan_node"]
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin")

            self.assertIn("olmayan_node", buf.getvalue())

    def test_olmayan_plugin_net_hata(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            io_iface.parca_defteri.pluginler["var_olan"] = PluginKaydi(
                ad="var_olan",
                plugin=plugin_yap("var_olan", lambda s, g, b: "x"),
                yol="test", eksik_nodelar=[],
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin yok_boyle_bisi")

            self.assertIn("diye bir plugin yok", buf.getvalue())

    def test_serbest_metinle_calistirma(self):
        """`/plugin <ad> serbest metin` -> `_metin` parametresi olarak gider."""
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            gelen = {}

            def govde(self, girdi, baglam):
                gelen["metin"] = girdi.metin
                return f"aldım: {girdi.metin}"

            p = plugin_yap("yankı", govde)
            io_iface.parca_defteri.pluginler["yankı"] = PluginKaydi(
                ad="yankı", plugin=p, yol="test", eksik_nodelar=[]
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin yankı merhaba dünya")

            self.assertEqual(gelen["metin"], "merhaba dünya")
            self.assertIn("aldım: merhaba dünya", buf.getvalue())

    def test_anahtar_deger_parametreleriyle_calistirma(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            gelen = {}

            def govde(self, girdi, baglam):
                gelen["parametreler"] = dict(girdi.parametreler)
                return "tamam"

            p = plugin_yap(
                "ayarlayici", govde, parametreler={"hedef": "?", "sayi": "?"}
            )
            io_iface.parca_defteri.pluginler["ayarlayici"] = PluginKaydi(
                ad="ayarlayici", plugin=p, yol="test", eksik_nodelar=[]
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin ayarlayici hedef=ev sayi=3")

            self.assertEqual(gelen["parametreler"], {"hedef": "ev", "sayi": "3"})

    def test_eksik_bagimlilikla_calistirinca_net_hata(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            p = plugin_yap("calismaz", lambda s, g, b: "hiç çalışmamalı")
            io_iface.parca_defteri.pluginler["calismaz"] = PluginKaydi(
                ad="calismaz", plugin=p, yol="test", eksik_nodelar=["yok_node"]
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/plugin calismaz")

            self.assertIn("yok_node", buf.getvalue())

    def test_arayuz_zaten_aciksa_yenisi_kurulmaz(self):
        """`/arayuz` zaten açıksa (`self._arayuz` set), `/plugin` yeni
        bir Arayuz KURMAMALI — var olanı kullanmalı (aynı sunucu,
        aynı jeton, ikinci bir HTTP sunucusu açılmasın diye)."""
        with tempfile.TemporaryDirectory() as tmp:
            io_iface = make_io(tmp)
            p = plugin_yap("x", lambda s, g, b: "ok")
            io_iface.parca_defteri.pluginler["x"] = PluginKaydi(
                ad="x", plugin=p, yol="test", eksik_nodelar=[]
            )

            cagrildi = {}

            class SahteArayuz:
                def plugin_calistir(self, ad, parametreler):
                    cagrildi["ad"] = ad
                    return {"cikti": "sahte-arayuz-cevabı"}

            io_iface._arayuz = SahteArayuz()

            with patch("core.arayuz.Arayuz") as YeniArayuzSinifi:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    io_iface._handle_command("/plugin x")

                YeniArayuzSinifi.assert_not_called()

            self.assertEqual(cagrildi["ad"], "x")
            self.assertIn("sahte-arayuz-cevabı", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
