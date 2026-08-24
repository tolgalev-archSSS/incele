"""
Node katmanı testleri — defter, denetim, keşif, ön eleme.

Model çağrılmaz; dosya sistemi gerçektir (geçici klasör).
Çalıştırma:  python3 -m unittest discover -s tests -v
"""

import inspect
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.node import Node, NodeBaglam, NodeGirdi, NodeHatasi  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402


class GecerliNode(Node):
    ad = "ozetle"
    tetik_ifadesi = "Bir metni özetlemek gerektiğinde."
    agirlik = "hafif"
    gerekce = "tek metin, tek model çağrısı"
    parametreler = {"metin": "özetlenecek metin"}

    def calistir(self, girdi, baglam):
        return baglam.modele_sor(girdi.parametre("metin"))


def node_yap(**alanlar):
    temel = dict(
        ad="deneme",
        tetik_ifadesi="Bir şey yapmak gerektiğinde.",
        agirlik="hafif",
        gerekce="tek adım, tek dosya okuma",
        parametreler={},
        calistir=lambda self, girdi, baglam: "ok",
    )
    temel.update(alanlar)
    return type("DenekNode", (Node,), temel)()


# --------------------------------------------------------------------- #
# Denetim: nesnel kontroller sert, sezgisel kontrol yumuşak
# --------------------------------------------------------------------- #
class TestNodeDenetimi(unittest.TestCase):
    def _kaydet(self, **alanlar):
        defter = NodeDefteri()
        return defter, defter.kaydet(node_yap(**alanlar))

    def test_valid_node_is_registered(self):
        defter, sonuc = self._kaydet()
        self.assertTrue(sonuc)
        self.assertEqual(len(defter), 1)

    def test_missing_justification_is_rejected(self):
        defter, sonuc = self._kaydet(gerekce="")
        self.assertFalse(sonuc)
        self.assertIn("gerekçe yok", defter.redler[0].sebep)

    def test_too_short_justification_is_rejected(self):
        defter, sonuc = self._kaydet(gerekce="hızlı")
        self.assertFalse(sonuc)
        self.assertIn("kısa", defter.redler[0].sebep)

    def test_abstract_justification_is_accepted_but_flagged(self):
        """Sezgisel kontrol yanılabilir; Node'u sessizce düşürmemeli."""
        defter, sonuc = self._kaydet(gerekce="güvenli olsun diye ağır işaretledim")
        self.assertTrue(sonuc, "sezgisel kontrol Node'u reddetmemeli")
        self.assertEqual(len(defter.uyarilar), 1)
        self.assertIn("soyut", defter.uyarilar[0][1])

    def test_missing_trigger_is_rejected(self):
        defter, sonuc = self._kaydet(tetik_ifadesi="")
        self.assertFalse(sonuc)
        self.assertIn("tetik_ifadesi", defter.redler[0].sebep)

    def test_overlong_trigger_is_rejected(self):
        defter, sonuc = self._kaydet(tetik_ifadesi="x" * 200)
        self.assertFalse(sonuc)
        self.assertIn("uzun", defter.redler[0].sebep)

    def test_invalid_weight_is_rejected(self):
        defter, sonuc = self._kaydet(agirlik="orta")
        self.assertFalse(sonuc)
        self.assertIn("ağırlık", defter.redler[0].sebep)

    def test_bad_parameter_shape_is_rejected(self):
        defter, sonuc = self._kaydet(parametreler=["a", "b"])
        self.assertFalse(sonuc)
        self.assertIn("parametreler", defter.redler[0].sebep)

    def test_unimplemented_node_is_rejected(self):
        sinif = type(
            "Yarim",
            (Node,),
            dict(
                ad="yarim",
                tetik_ifadesi="Bir şey.",
                agirlik="hafif",
                gerekce="tek adım, tek çağrı",
            ),
        )
        defter = NodeDefteri()
        self.assertFalse(defter.kaydet(sinif()))
        self.assertIn("calistir", defter.redler[0].sebep)

    def test_duplicate_name_is_rejected(self):
        defter = NodeDefteri()
        self.assertTrue(defter.kaydet(GecerliNode()))
        self.assertFalse(defter.kaydet(GecerliNode()))
        self.assertIn("zaten kayıtlı", defter.redler[0].sebep)


# --------------------------------------------------------------------- #
# Keşif: nodes/ klasörü taranır, bozuk dosya gövdeyi düşürmez
# --------------------------------------------------------------------- #
IYI_NODE = "\n".join(
    [
        "from core.node import Node",
        "",
        "class Toplayici(Node):",
        '    ad = "topla"',
        '    tetik_ifadesi = "İki sayıyı toplamak gerektiğinde."',
        '    agirlik = "hafif"',
        '    gerekce = "tek satır aritmetik, dosya yok"',
        '    parametreler = {"a": "birinci sayı", "b": "ikinci sayı"}',
        "",
        "    def calistir(self, girdi, baglam):",
        '        return str(int(girdi.parametre("a")) + int(girdi.parametre("b")))',
    ]
)

BOZUK_NODE = "bu gecerli python degil ((("

GEREKCESIZ_NODE = "\n".join(
    [
        "from core.node import Node",
        "",
        "class Tembel(Node):",
        '    ad = "tembel"',
        '    tetik_ifadesi = "Her zaman."',
        '    agirlik = "agir"',
        '    gerekce = ""',
        "",
        "    def calistir(self, girdi, baglam):",
        '        return "x"',
    ]
)


class TestNodeKesfi(unittest.TestCase):
    def _klasor(self, tmp, dosyalar):
        klasor = Path(tmp) / "nodes"
        klasor.mkdir()
        for ad, icerik in dosyalar.items():
            (klasor / ad).write_text(icerik, encoding="utf-8")
        return klasor

    def test_folder_is_scanned_and_valid_node_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            klasor = self._klasor(tmp, {"topla.py": IYI_NODE})
            defter = NodeDefteri()
            defter.klasoru_tara(klasor)
            self.assertEqual(len(defter), 1)
            self.assertIsNotNone(defter.bul("topla"))

    def test_discovered_node_actually_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            klasor = self._klasor(tmp, {"topla.py": IYI_NODE})
            defter = NodeDefteri()
            defter.klasoru_tara(klasor)
            node = defter.bul("topla")
            sonuc = node.calistir(
                NodeGirdi(parametreler={"a": "2", "b": "3"}),
                NodeBaglam(modele_sor=lambda p: ""),
            )
            self.assertEqual(sonuc, "5")

    def test_broken_file_does_not_bring_the_body_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            klasor = self._klasor(tmp, {"bozuk.py": BOZUK_NODE, "topla.py": IYI_NODE})
            defter = NodeDefteri()
            defter.klasoru_tara(klasor)
            self.assertEqual(len(defter), 1, "sağlam Node yine de yüklenmeli")
            self.assertTrue(any("yüklenemedi" in r.sebep for r in defter.redler))

    def test_rejection_reason_is_visible(self):
        """'Node'um neden çalışmıyor' sorusu tek bakışta cevaplanabilmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            klasor = self._klasor(tmp, {"tembel.py": GEREKCESIZ_NODE})
            defter = NodeDefteri()
            defter.klasoru_tara(klasor)
            self.assertEqual(len(defter), 0)
            red = defter.redler[0]
            self.assertIn("tembel.py", red.kaynak)
            self.assertIn("gerekçe", red.sebep)

    def test_underscore_files_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            klasor = self._klasor(tmp, {"_yardimci.py": IYI_NODE})
            defter = NodeDefteri()
            defter.klasoru_tara(klasor)
            self.assertEqual(len(defter), 0)

    def test_missing_folder_is_not_an_error(self):
        defter = NodeDefteri()
        defter.klasoru_tara(Path("/yok/boyle/klasor"))
        self.assertEqual(len(defter), 0)


# --------------------------------------------------------------------- #
# Çalıştırma ve ağırlık
# --------------------------------------------------------------------- #
class TestNodeCalistirma(unittest.TestCase):
    def test_node_uses_the_model_given_by_the_context(self):
        cagrilan = {}

        def modele_sor(prompt):
            cagrilan["prompt"] = prompt
            return "ÖZET"

        sonuc = GecerliNode().calistir(
            NodeGirdi(parametreler={"metin": "uzun metin"}),
            NodeBaglam(modele_sor=modele_sor),
        )
        self.assertEqual(sonuc, "ÖZET")
        self.assertEqual(cagrilan["prompt"], "uzun metin")

    def test_node_cannot_choose_its_own_model(self):
        """Ağırlık bir temenni değil: Node'un model seçme yolu yoktur."""
        alanlar = inspect.signature(NodeBaglam).parameters
        self.assertNotIn("agirlik", alanlar)
        self.assertNotIn("model_client", alanlar)

    def test_missing_parameter_raises_node_error(self):
        with self.assertRaises(NodeHatasi):
            GecerliNode().calistir(
                NodeGirdi(metin=""), NodeBaglam(modele_sor=lambda p: "")
            )


# --------------------------------------------------------------------- #
# Ön eleme — iki aşamalı seçimin birinci aşaması
# --------------------------------------------------------------------- #
class TestOnEleme(unittest.TestCase):
    def _defter(self):
        defter = NodeDefteri()
        tanimlar = [
            ("dosya_oku", "Bir dosyanın içeriğini okumak gerektiğinde."),
            ("resim_kucult", "Bir resmi yeniden boyutlandırmak gerektiğinde."),
            ("takvim_ekle", "Takvime bir randevu eklemek gerektiğinde."),
        ]
        for ad, tetik in tanimlar:
            defter.kaydet(node_yap(ad=ad, tetik_ifadesi=tetik))
        return defter

    def test_prefilter_narrows_to_the_relevant_node(self):
        defter = self._defter()
        adaylar = defter.adaylar("şu dosyanın içeriğini okur musun", k=2)
        self.assertEqual(adaylar[0].ad, "dosya_oku")
        self.assertLessEqual(len(adaylar), 2)

    def test_prefilter_never_returns_empty(self):
        """Hiçbiri tutmasa bile Dispatcher'a boş liste gitmez."""
        defter = self._defter()
        self.assertTrue(defter.adaylar("zzz qqq", k=2))

    def test_prefilter_calls_no_model(self):
        defter = self._defter()
        self.assertNotIn("model", inspect.signature(defter.adaylar).parameters)


# --------------------------------------------------------------------- #
# B-07 · Çakışmada öncelik
# --------------------------------------------------------------------- #
CAKISAN = "\n".join(
    [
        "from core.node import Node",
        "",
        "class Cakisan(Node):",
        '    ad = "cakisan"',
        '    tetik_ifadesi = "Çakışma denemesi gerektiğinde."',
        '    aciklama = "KAYNAK"',
        '    agirlik = "hafif"',
        '    gerekce = "tek adım, tek kaynak"',
        "    parametreler = {}",
        "",
        "    def calistir(self, girdi, baglam) -> str:",
        '        return "x"',
    ]
)


class TestCakisma(unittest.TestCase):
    def _iki_klasor(self, tmp):
        gelen = Path(tmp) / "nodes"
        kurulu = Path(tmp) / "nodes_kurulu"
        gelen.mkdir()
        kurulu.mkdir()
        (gelen / "cakisan.py").write_text(
            CAKISAN.replace("KAYNAK", "gelen kutusu"), encoding="utf-8"
        )
        (kurulu / "cakisan.py").write_text(
            CAKISAN.replace("KAYNAK", "kurulu"), encoding="utf-8"
        )
        return gelen, kurulu

    def test_installed_wins_over_inbox(self):
        """B-07: künyeli kurulu Node, gelen kutusundaki dosyayla ezilmemeli."""
        with tempfile.TemporaryDirectory() as tmp:
            gelen, kurulu = self._iki_klasor(tmp)
            defter = NodeDefteri()
            defter.klasoru_tara(gelen, oncelik=0)
            defter.klasoru_tara(kurulu, oncelik=10)
            self.assertEqual(defter.bul("cakisan").aciklama, "kurulu")

    def test_collision_is_reported_not_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            gelen, kurulu = self._iki_klasor(tmp)
            defter = NodeDefteri()
            defter.klasoru_tara(gelen, oncelik=0)
            defter.klasoru_tara(kurulu, oncelik=10)
            self.assertTrue(defter.cakismalar)
            mesaj = defter.cakismalar[0]
            self.assertIn("nodes/", mesaj)
            self.assertIn("nodes_kurulu/", mesaj)

    def test_scan_order_does_not_change_the_winner(self):
        """Sonuç sıraya değil önceliğe bağlı olmalı."""
        with tempfile.TemporaryDirectory() as tmp:
            gelen, kurulu = self._iki_klasor(tmp)
            defter = NodeDefteri()
            defter.klasoru_tara(kurulu, oncelik=10)
            defter.klasoru_tara(gelen, oncelik=0)
            self.assertEqual(defter.bul("cakisan").aciklama, "kurulu")


if __name__ == "__main__":
    unittest.main()
