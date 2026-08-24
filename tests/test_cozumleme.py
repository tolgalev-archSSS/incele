"""
İş çözümleme ve plugin/mod türü testleri.

Model çağrılmaz; `decide` ve `send` sahte istemciyle karşılanır.
"""

import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dispatcher import Dispatcher  # noqa: E402
from core.node import MOD, PLUGIN, Node  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_yazar import NodeYazar, statik_denetim  # noqa: E402
from core.slot import SlotContext  # noqa: E402
from core.tetikleyiciler import TetikDefteri, Tetikleyici  # noqa: E402

MEVCUT_NODE = textwrap.dedent(
    '''
    from core.node import Node

    class MetinOzetle(Node):
        ad = "metin_ozetle"
        tetik_ifadesi = "Bir metni özetlemek gerektiğinde."
        aciklama = "Metni özetler."
        agirlik = "hafif"
        gerekce = "tek model çağrısı, dosya yok"
        parametreler = {"metin": "özetlenecek metin"}

        def calistir(self, girdi, baglam) -> str:
            return baglam.modele_sor(girdi.parametre("metin"))
    '''
).strip()


class SahteIstemci:
    def __init__(self, karar="", kod=""):
        self.karar = karar
        self.kod = kod
        self.karar_agirliklari = []
        self.yazim_agirliklari = []

    def decide(self, prompt, agirlik="hafif"):
        self.karar_agirliklari.append(agirlik)
        return self.karar

    def send(self, messages, on_token=None, agirlik="hafif"):
        self.yazim_agirliklari.append(agirlik)
        return self.kod


# --------------------------------------------------------------------- #
# Çözümleme: "bu istek kaç iş?"
# --------------------------------------------------------------------- #
class TestCozumleme(unittest.TestCase):
    def _yazar(self, tmp, karar, mevcut=True):
        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        if mevcut:
            (nodes / "metin_ozetle.py").write_text(MEVCUT_NODE, encoding="utf-8")
        return NodeYazar(nodes_kok=nodes, model_client=SahteIstemci(karar=karar))

    def test_multi_job_request_is_split(self):
        karar = (
            '{"isler": ['
            '{"ad": "resim_metne", "aciklama": "Fotoğraftaki yazıyı metne çevirir"},'
            '{"ad": "ozet", "aciklama": "Metni özetler", "mevcut": "metin_ozetle"},'
            '{"ad": "ders_notu_yap", "aciklama": "Ders notu biçimine sokar"}'
            '], "gerekce": "üç ayrı adım"}'
        )
        with tempfile.TemporaryDirectory() as tmp:
            c = self._yazar(tmp, karar).cozumle("notları metne çevir özetle ders notu yap")
            self.assertTrue(c.basarili)
            self.assertEqual(len(c.isler), 3)
            self.assertEqual([i.ad for i in c.eksikler], ["resim_metne", "ders_notu_yap"])

    def test_existing_node_is_recognised(self):
        karar = '{"isler": [{"ad": "ozet", "aciklama": "x", "mevcut": "metin_ozetle"}]}'
        with tempfile.TemporaryDirectory() as tmp:
            c = self._yazar(tmp, karar).cozumle("özetle")
            self.assertEqual(c.eksikler, [], "var olan Node tekrar yazılmamalı")

    def test_hallucinated_existing_node_is_ignored(self):
        """Model 'bu zaten var' derse ama Node yoksa, yazılacak sayılmalı."""
        karar = '{"isler": [{"ad": "x", "aciklama": "y", "mevcut": "yok_boyle"}]}'
        with tempfile.TemporaryDirectory() as tmp:
            c = self._yazar(tmp, karar).cozumle("bir şey")
            self.assertEqual(len(c.eksikler), 1)

    def test_decomposition_uses_the_heavy_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar = self._yazar(tmp, '{"isler": [{"ad": "a", "aciklama": "b"}]}')
            yazar.cozumle("bir şey")
            self.assertEqual(yazar.model_client.karar_agirliklari, ["agir"])

    def test_broken_json_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self._yazar(tmp, "bu json değil").cozumle("bir şey")
            self.assertFalse(c.basarili)
            self.assertTrue(c.hata)

    def test_single_job_stays_single(self):
        karar = '{"isler": [{"ad": "resim_metne", "aciklama": "OCR"}]}'
        with tempfile.TemporaryDirectory() as tmp:
            c = self._yazar(tmp, karar).cozumle("fotoğrafı metne çevir")
            self.assertEqual(len(c.isler), 1)
            self.assertEqual(len(c.eksikler), 1)


# --------------------------------------------------------------------- #
# plugin / mod
# --------------------------------------------------------------------- #
def node_yap(ad, tur=PLUGIN, parametreler=None):
    return type(
        "N",
        (Node,),
        dict(
            ad=ad,
            tetik_ifadesi=f"{ad} gerektiğinde.",
            agirlik="hafif",
            gerekce="tek adım, tek kaynak, dallanma yok",
            parametreler=parametreler or {},
            tur=tur,
            calistir=lambda self, g, b: f"{ad} tamam",
        ),
    )()


class SahteZincirIstemci:
    def __init__(self, kararlar):
        self.kararlar = list(kararlar)

    def decide(self, prompt, agirlik="hafif"):
        return self.kararlar.pop(0) if self.kararlar else '{"adimlar": []}'

    def send(self, messages, on_token=None, agirlik="hafif"):
        return "cevap"


class TestTur(unittest.TestCase):
    def _disp(self, nodelar, kararlar=(), tetikler=()):
        defter = NodeDefteri()
        for n in nodelar:
            defter.kaydet(n)
        tdefter = TetikDefteri()
        for t in tetikler:
            tdefter.ekle(t)
        return Dispatcher(
            model_client=SahteZincirIstemci(kararlar),
            node_defteri=defter,
            tetik_defteri=tdefter,
            eylem_fiilleri=["yap", "özetle"],
            bildir=lambda m: None,
        )

    def _calistir(self, disp, metin):
        return disp.before_model(SlotContext(user_input=metin, messages=[]))

    def test_default_type_is_plugin(self):
        self.assertEqual(Node.tur, PLUGIN)

    def test_invalid_type_is_rejected_at_registration(self):
        defter = NodeDefteri()
        self.assertFalse(defter.kaydet(node_yap("x", tur="yarim")))
        self.assertIn("tür", defter.redler[0].sebep)

    def test_mod_cannot_be_the_first_step_of_a_chain(self):
        plan = '{"adimlar": [{"node": "sadece_mod"}]}'
        disp = self._disp([node_yap("sadece_mod", tur=MOD)], kararlar=[plan, plan])
        self.assertIsNone(
            self._calistir(disp, "bir şey yap"), "mod zinciri başlatmamalı"
        )

    def test_mod_is_fine_as_a_later_step(self):
        plan = '{"adimlar": [{"node": "basla"}, {"node": "devam_mod"}]}'
        disp = self._disp(
            [node_yap("basla"), node_yap("devam_mod", tur=MOD)], kararlar=[plan]
        )
        sonuc = self._calistir(disp, "bir şey yap")
        self.assertIn("devam_mod tamam", sonuc)

    def test_trigger_cannot_point_at_a_mod(self):
        disp = self._disp(
            [node_yap("sadece_mod", tur=MOD)],
            tetikler=[Tetikleyici(de="şunu çalıştır", calistir="sadece_mod")],
        )
        sonuc = self._calistir(disp, "şunu çalıştır")
        self.assertIn("mod", sonuc)
        self.assertIn("tek başına çalışamaz", sonuc)

    def test_static_check_catches_bad_type(self):
        kod = textwrap.dedent(
            '''
            from core.node import Node

            class Yarim(Node):
                ad = "yarim_tur"
                tetik_ifadesi = "Bir şey gerektiğinde."
                aciklama = "x"
                agirlik = "hafif"
                gerekce = "tek adım, tek kaynak"
                parametreler = {}
                tur = "yarim"

                def calistir(self, girdi, baglam) -> str:
                    return "x"
            '''
        ).strip()
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "t.py"
            yol.write_text(kod, encoding="utf-8")
            rapor = statik_denetim(yol)
            self.assertFalse(rapor.gecerli)
            self.assertTrue(any("tur" in s for s in rapor.sorunlar), rapor.sorunlar)

    def test_mod_node_is_registered_normally(self):
        defter = NodeDefteri()
        self.assertTrue(defter.kaydet(node_yap("bir_mod", tur=MOD)))
        self.assertEqual(defter.bul("bir_mod").tur, MOD)


if __name__ == "__main__":
    unittest.main()
