"""
Plugin menü json sidecar testleri — Bölüm 65.

Her plugin'in yanında düzenlenebilir bir `<ad>.menu.json` künyesi
oluşur/uygulanır. Gerçek dosya sistemi (geçici dizin) kullanılıyor.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.parca_defteri import ParcaDefteri  # noqa: E402

PLUGIN_KAYNAGI = '''
from core.plugin import Plugin

class Ornek(Plugin):
    ad = "ornek"
    baslik = "Örnek Başlık"
    aciklama = "test"
    menu = "Araçlar"
    ust_menu = False
    gerekli_nodelar = []
    parametreler = {}

    def calistir(self, girdi, baglam):
        return "tamam"
'''


class MenuJsonTest(unittest.TestCase):
    def _yaz_plugin(self, klasor: Path, ad: str = "ornek") -> Path:
        yol = klasor / f"{ad}.py"
        yol.write_text(PLUGIN_KAYNAGI, encoding="utf-8")
        return yol

    def test_sidecar_yoksa_kod_ici_varsayilanlarla_olusturulur(self):
        with self._gecici() as klasor:
            self._yaz_plugin(klasor)
            ParcaDefteri().pluginleri_tara(klasor, node_adlari=[])

            json_yolu = klasor / "ornek.menu.json"
            self.assertTrue(json_yolu.exists())
            veri = json.loads(json_yolu.read_text())
            self.assertEqual(veri["menu"], "Araçlar")
            self.assertEqual(veri["baslik"], "Örnek Başlık")
            self.assertEqual(veri["ust_menu"], False)

    def test_sidecar_varsa_plugin_uzerine_yazar(self):
        with self._gecici() as klasor:
            self._yaz_plugin(klasor)
            (klasor / "ornek.menu.json").write_text(
                json.dumps({"menu": "Yeni Kategori", "baslik": "Değişti", "ust_menu": True}),
                encoding="utf-8",
            )

            pd = ParcaDefteri()
            pd.pluginleri_tara(klasor, node_adlari=[])

            plugin = pd.plugin_bul("ornek").plugin
            self.assertEqual(plugin.menu, "Yeni Kategori")
            self.assertEqual(plugin.baslik, "Değişti")
            self.assertTrue(plugin.ust_menu)

    def test_sidecar_kismi_bilgi_icerirse_diger_alanlar_koddaki_gibi_kalir(self):
        with self._gecici() as klasor:
            self._yaz_plugin(klasor)
            (klasor / "ornek.menu.json").write_text(
                json.dumps({"menu": "Sadece Bu Değişti"}), encoding="utf-8"
            )

            pd = ParcaDefteri()
            pd.pluginleri_tara(klasor, node_adlari=[])

            plugin = pd.plugin_bul("ornek").plugin
            self.assertEqual(plugin.menu, "Sadece Bu Değişti")
            self.assertEqual(plugin.baslik, "Örnek Başlık")  # koddaki gibi kaldı
            self.assertFalse(plugin.ust_menu)  # koddaki gibi kaldı

    def test_bozuk_json_kaydi_engellemez_sadece_uyarir(self):
        with self._gecici() as klasor:
            self._yaz_plugin(klasor)
            (klasor / "ornek.menu.json").write_text("{ bozuk json", encoding="utf-8")

            pd = ParcaDefteri()
            pd.pluginleri_tara(klasor, node_adlari=[])

            # Kayıt engellenmedi, koddaki değerlerle geldi.
            plugin = pd.plugin_bul("ornek").plugin
            self.assertEqual(plugin.menu, "Araçlar")
            self.assertEqual(pd.redler, [])

    def test_yeni_menu_adi_sistemde_yoksa_kayit_yine_de_basarili(self):
        """`menuler()` menüleri dinamik türetir — sabit bir liste yok,
        dolayısıyla önceden var olmayan bir kategori adı kayda engel
        değildir (bkz. parca_defteri.py docstring)."""
        with self._gecici() as klasor:
            self._yaz_plugin(klasor)
            (klasor / "ornek.menu.json").write_text(
                json.dumps({"menu": "Daha Önce Hiç Olmayan Kategori"}),
                encoding="utf-8",
            )

            pd = ParcaDefteri()
            pd.pluginleri_tara(klasor, node_adlari=[])

            self.assertEqual(pd.redler, [])
            self.assertIsNotNone(pd.plugin_bul("ornek"))

    class _gecici:
        """`tempfile.TemporaryDirectory`'yi `Path` döndürecek şekilde sarar."""

        def __enter__(self):
            import tempfile

            self._tmp = tempfile.TemporaryDirectory()
            return Path(self._tmp.name)

        def __exit__(self, *exc):
            self._tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
