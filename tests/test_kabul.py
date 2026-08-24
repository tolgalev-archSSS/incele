"""
`core/kabul.py` testleri — Bölüm 65.

Gerçek dosya sistemi kullanılıyor (geçici dizin), çünkü asıl doğrulanan
şey dosya taşıma davranışı. Kod hiçbir zaman import/exec edilmiyor —
yalnızca AST üzerinden okunuyor, testler de bunu bozmadan sınıyor.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.kabul import denetle, tara_ve_yerlestir  # noqa: E402

NODE_GECERLI = '''
from core.node import Node

class Ornek(Node):
    ad = "ornek_node"
    tetik_ifadesi = "Örnek bir Node gerektiğinde."
    agirlik = "hafif"
    gerekce = "tek adım, tek kaynak, dallanma yok"
    parametreler = {}

    def calistir(self, girdi, baglam):
        return "tamam"
'''

PLUGIN_GECERLI = '''
from core.plugin import Plugin

class Ornek(Plugin):
    ad = "ornek_plugin"
    baslik = "Örnek Plugin"
    aciklama = "test"
    gerekli_nodelar = []
    parametreler = {}

    def calistir(self, girdi, baglam):
        return "tamam"
'''

ORGAN_GECERLI = '''
from core.girdi import GirdiOrgani

class Ornek(GirdiOrgani):
    ad = "ornek_organ"

    def baslat(self, gonder):
        pass

    def durdur(self):
        pass
'''


class KabulDenetleTest(unittest.TestCase):
    def _yaz(self, icerik: str) -> Path:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        )
        tmp.write(icerik)
        tmp.close()
        self.addCleanup(lambda: Path(tmp.name).unlink(missing_ok=True))
        return Path(tmp.name)

    def test_node_dogru_tespit_edilir(self):
        sonuc = denetle(self._yaz(NODE_GECERLI))
        self.assertEqual(sonuc.tur, "node")
        self.assertTrue(sonuc.gecerli)

    def test_plugin_dogru_tespit_edilir(self):
        sonuc = denetle(self._yaz(PLUGIN_GECERLI))
        self.assertEqual(sonuc.tur, "plugin")
        self.assertTrue(sonuc.gecerli)

    def test_organ_dogru_tespit_edilir(self):
        sonuc = denetle(self._yaz(ORGAN_GECERLI))
        self.assertEqual(sonuc.tur, "organ")
        self.assertTrue(sonuc.gecerli)

    def test_taninmayan_sinif_reddedilir(self):
        sonuc = denetle(self._yaz("class Rastgele:\n    pass\n"))
        self.assertIsNone(sonuc.tur)
        self.assertFalse(sonuc.gecerli)
        self.assertIn("Node, Plugin ya da GirdiOrgani", sonuc.sorunlar[0])

    def test_sozdizimi_hatasi_reddedilir(self):
        sonuc = denetle(self._yaz("def calistir(:\n  pass"))
        self.assertFalse(sonuc.gecerli)
        self.assertIn("sözdizimi hatası", sonuc.sorunlar[0])

    def test_yasakli_import_reddedilir(self):
        """`dışarıdan yazılan Node'lara karşı kendini korumuş olur` —
        kullanıcının istediği tam olarak bu: gövdenin iç modülünü
        import eden bir dosya asla kabul edilmez."""
        icerik = PLUGIN_GECERLI.replace(
            "from core.plugin import Plugin",
            "from core.plugin import Plugin\nfrom core.dispatcher import Dispatcher",
        )
        sonuc = denetle(self._yaz(icerik))
        self.assertFalse(sonuc.gecerli)
        self.assertTrue(any("core.dispatcher" in s for s in sonuc.sorunlar))

    def test_plugin_calistir_eksikse_reddedilir(self):
        icerik = PLUGIN_GECERLI.replace(
            "    def calistir(self, girdi, baglam):\n        return \"tamam\"\n", ""
        )
        sonuc = denetle(self._yaz(icerik))
        self.assertFalse(sonuc.gecerli)
        self.assertTrue(any("calistir" in s for s in sonuc.sorunlar))

    def test_organ_baslat_eksikse_reddedilir(self):
        icerik = ORGAN_GECERLI.replace(
            "    def baslat(self, gonder):\n        pass\n", ""
        )
        sonuc = denetle(self._yaz(icerik))
        self.assertFalse(sonuc.gecerli)
        self.assertTrue(any("baslat" in s for s in sonuc.sorunlar))

    def test_gecersiz_ad_reddedilir(self):
        icerik = PLUGIN_GECERLI.replace('ad = "ornek_plugin"', 'ad = "geçersiz ad!"')
        sonuc = denetle(self._yaz(icerik))
        self.assertFalse(sonuc.gecerli)

    def test_kod_hic_calistirilmiyor(self):
        """Dosyanın en tepesinde patlayacak bir yan etki olsa bile
        (örn. sonsuz döngü, dosya silme) denetim asla tetiklemez —
        çünkü hiç import/exec edilmiyor, yalnızca AST okunuyor."""
        tehlikeli = (
            "import sys\n"
            "sys.exit(1)  # eğer bu satır çalışırsa test hiç bitmez\n"
            + PLUGIN_GECERLI
        )
        sonuc = denetle(self._yaz(tehlikeli))
        # sys zaten yasaklı modül değil ama önemli olan: exec olmadı,
        # test buraya kadar geldi (sys.exit tetiklenmedi).
        self.assertIsNotNone(sonuc.tur)


class TaraVeYerlestirTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.proje = Path(self._tmp.name)
        self.kabul = self.proje / "kabul"
        self.kabul.mkdir()

    def _yaz(self, ad: str, icerik: str) -> None:
        (self.kabul / ad).write_text(icerik, encoding="utf-8")

    def test_gecerli_ucu_de_dogru_klasore_tasinir(self):
        self._yaz("a.py", NODE_GECERLI)
        self._yaz("b.py", PLUGIN_GECERLI)
        self._yaz("c.py", ORGAN_GECERLI)

        sonuclar = tara_ve_yerlestir(self.kabul, self.proje)

        self.assertEqual(len(sonuclar), 3)
        self.assertTrue(all(s.tasindi_mi for s in sonuclar))
        self.assertTrue((self.proje / "nodes" / "a.py").exists())
        self.assertTrue((self.proje / "pluginler" / "b.py").exists())
        self.assertTrue((self.proje / "organlar" / "c.py").exists())
        self.assertEqual(list(self.kabul.iterdir()), [])

    def test_gecersiz_dosya_kabulde_kalir_silinmez(self):
        self._yaz("bozuk.py", "class Rastgele:\n    pass\n")

        sonuclar = tara_ve_yerlestir(self.kabul, self.proje)

        self.assertEqual(len(sonuclar), 1)
        self.assertFalse(sonuclar[0].tasindi_mi)
        self.assertTrue((self.kabul / "bozuk.py").exists())  # silinmedi

    def test_hedefte_ayni_adda_dosya_varsa_ezmez(self):
        (self.proje / "pluginler").mkdir()
        (self.proje / "pluginler" / "b.py").write_text("# zaten kurulu")
        self._yaz("b.py", PLUGIN_GECERLI)

        sonuclar = tara_ve_yerlestir(self.kabul, self.proje)

        self.assertFalse(sonuclar[0].tasindi_mi)
        self.assertEqual(
            (self.proje / "pluginler" / "b.py").read_text(), "# zaten kurulu"
        )  # ezilmedi
        self.assertTrue((self.kabul / "b.py").exists())  # kabul'de de kaldı

    def test_bos_ya_da_olmayan_kabul_dizini_patlamaz(self):
        self.assertEqual(tara_ve_yerlestir(self.kabul, self.proje), [])
        self.assertEqual(
            tara_ve_yerlestir(self.proje / "yok_boyle_dizin", self.proje), []
        )

    def test_alt_cizgiyle_baslayan_dosya_atlanir(self):
        self._yaz("_taslak.py", PLUGIN_GECERLI)
        sonuclar = tara_ve_yerlestir(self.kabul, self.proje)
        self.assertEqual(sonuclar, [])
        self.assertTrue((self.kabul / "_taslak.py").exists())

    def test_arayuz_dosyasi_olan_plugin_yardimcisiyla_birlikte_tasinir(self):
        """Bölüm 71 — `arayuz_dosyasi` alanı doluysa o dosya da BİRLİKTE
        taşınmalı, yoksa `plugin_arayuzu()` onu yeni konumda bulamaz."""
        icerik = PLUGIN_GECERLI.replace(
            "    gerekli_nodelar = []",
            '    arayuz_dosyasi = "b.html"\n    gerekli_nodelar = []',
        )
        self._yaz("b.py", icerik)
        (self.kabul / "b.html").write_text("<h1>merhaba</h1>", encoding="utf-8")

        sonuclar = tara_ve_yerlestir(self.kabul, self.proje)

        self.assertTrue(sonuclar[0].tasindi_mi)
        self.assertEqual(sonuclar[0].yardimci_dosya, "b.html")
        self.assertTrue((self.proje / "pluginler" / "b.py").exists())
        self.assertTrue((self.proje / "pluginler" / "b.html").exists())
        self.assertFalse((self.kabul / "b.html").exists())  # kabul'de kalmadı

    def test_arayuz_dosyasi_eksikse_plugin_yine_de_kurulur(self):
        """Yardımcı dosya kabul/'de yoksa plugin YİNE DE kurulur —
        yalnızca kendi arayüzü olmadan (menüde normal form görünür).
        Engelleyici değil."""
        icerik = PLUGIN_GECERLI.replace(
            "    gerekli_nodelar = []",
            '    arayuz_dosyasi = "olmayan.html"\n    gerekli_nodelar = []',
        )
        self._yaz("b.py", icerik)
        # b.html hiç yazılmadı

        sonuclar = tara_ve_yerlestir(self.kabul, self.proje)

        self.assertTrue(sonuclar[0].tasindi_mi)
        self.assertTrue((self.proje / "pluginler" / "b.py").exists())


if __name__ == "__main__":
    unittest.main()
