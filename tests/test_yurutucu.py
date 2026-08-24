"""
Node yürütücüsü testleri (denetim bulguları B-01, B-05).

Süreçler GERÇEKTEN başlatılır — asıl sınanan davranış kuşatmanın kendisi.
"""

import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_yurutucu import NodeYurutucu  # noqa: E402
from core.pipeline import Pipeline  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402

KOK = Path(__file__).resolve().parent.parent


def node_dosyasi(tmp, ad, govde, agirlik="hafif", parametreler="{}"):
    """
    `govde` zaten 4 boşluk girintili gelir; dedent kullanılmaz — dedent
    metodun girintisini de siler ve calistir sınıfın dışına düşer.
    """
    kod = "\n".join(
        [
            "from core.node import Node, NodeHatasi, YenidenPlanla",
            "",
            "",
            "class Denek(Node):",
            f'    ad = "{ad}"',
            f'    tetik_ifadesi = "{ad} gerektiğinde."',
            '    aciklama = "deneme"',
            f'    agirlik = "{agirlik}"',
            '    gerekce = "tek adım, tek kaynak, dallanma yok"',
            f"    parametreler = {parametreler}",
            "",
            govde,
            "",
        ]
    )
    yol = Path(tmp) / f"{ad}.py"
    yol.write_text(kod, encoding="utf-8")
    return yol


class SahteModel:
    def __init__(self):
        self.agirliklar = []

    def send(self, messages, on_token=None, agirlik="hafif"):
        self.agirliklar.append(agirlik)
        return "(model cevabı)"


class TestKusatma(unittest.TestCase):
    def _calistir(self, tmp, ad, govde, zaman_asimi=5, **kw):
        yol = node_dosyasi(tmp, ad, govde, **kw)
        defter = NodeDefteri()
        defter.klasoru_tara(Path(tmp))
        node = defter.bul(ad)
        self.assertIsNotNone(node, "Node kaydolmalıydı")
        model = SahteModel()
        y = NodeYurutucu(proje_kok=KOK, model_client=model, zaman_asimi=zaman_asimi)
        return y.calistir(node, yol, parametreler={"metin": "merhaba"}), model

    def test_healthy_node_runs_in_subprocess(self):
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            '        return girdi.parametre("metin").upper()'
        )
        with tempfile.TemporaryDirectory() as tmp:
            sonuc, _ = self._calistir(
                tmp, "buyuk", govde, parametreler='{"metin": "girdi"}'
            )
            self.assertTrue(sonuc.gecti, sonuc.hata)
            self.assertEqual(sonuc.cikti, "MERHABA")

    def test_infinite_loop_is_killed_not_hung(self):
        """B-01: takılan Node gövdeyi kilitlememeli."""
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            "        while True:\n"
            "            pass"
        )
        with tempfile.TemporaryDirectory() as tmp:
            basla = time.time()
            sonuc, _ = self._calistir(tmp, "sonsuz", govde, zaman_asimi=3)
            gecen = time.time() - basla
            self.assertFalse(sonuc.gecti)
            self.assertEqual(sonuc.hata_turu, "zaman_asimi")
            self.assertLess(gecen, 15, "zaman aşımı işlemeliydi")

    def test_crashing_node_does_not_bring_the_body_down(self):
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            "        return 1 / 0"
        )
        with tempfile.TemporaryDirectory() as tmp:
            sonuc, _ = self._calistir(tmp, "coken", govde)
            self.assertFalse(sonuc.gecti)
            self.assertEqual(sonuc.hata_turu, "beklenmedik")
            self.assertIn("ZeroDivisionError", sonuc.hata)

    def test_node_error_is_reported_as_such(self):
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            '        raise NodeHatasi("dosya bulunamadı")'
        )
        with tempfile.TemporaryDirectory() as tmp:
            sonuc, _ = self._calistir(tmp, "hatali", govde)
            self.assertEqual(sonuc.hata_turu, "node_hatasi")
            self.assertIn("dosya bulunamadı", sonuc.hata)

    def test_non_string_return_is_caught(self):
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            "        return 42"
        )
        with tempfile.TemporaryDirectory() as tmp:
            sonuc, _ = self._calistir(tmp, "sayi", govde)
            self.assertEqual(sonuc.hata_turu, "sozlesme")

    def test_replan_survives_the_process_boundary(self):
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            '        raise YenidenPlanla("aslında kod işi", "kod yaz")'
        )
        with tempfile.TemporaryDirectory() as tmp:
            sonuc, _ = self._calistir(tmp, "sinifla", govde)
            self.assertEqual(sonuc.hata_turu, "yeniden_planla")
            self.assertIn("kod işi", sonuc.hata)
            self.assertEqual(sonuc.cikti, "kod yaz")


class TestModelKoprusu(unittest.TestCase):
    """Model istemcisi ana süreçte yaşar; alt süreç köprüden sorar."""

    def _calistir(self, tmp, agirlik):
        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            '        return "DEDI: " + baglam.modele_sor("soru")'
        )
        yol = node_dosyasi(tmp, "soran", govde, agirlik=agirlik)
        defter = NodeDefteri()
        defter.klasoru_tara(Path(tmp))
        model = SahteModel()
        y = NodeYurutucu(proje_kok=KOK, model_client=model, zaman_asimi=10)
        return y.calistir(defter.bul("soran"), yol), model

    def test_model_call_crosses_the_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            sonuc, model = self._calistir(tmp, "hafif")
            self.assertTrue(sonuc.gecti, sonuc.hata)
            self.assertEqual(sonuc.cikti, "DEDI: (model cevabı)")
            self.assertEqual(model.agirliklar, ["hafif"])

    def test_node_weight_is_preserved_across_the_bridge(self):
        """Ağırlık kuralı süreç sınırında kaybolmamalı (Bölüm 15)."""
        with tempfile.TemporaryDirectory() as tmp:
            _, model = self._calistir(tmp, "agir")
            self.assertEqual(model.agirliklar, ["agir"])

    def test_model_error_reaches_the_node_as_an_error(self):
        class PatlayanModel:
            def send(self, messages, on_token=None, agirlik="hafif"):
                raise RuntimeError("model öldü")

        govde = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            "        try:\n"
            '            return baglam.modele_sor("soru")\n'
            "        except Exception as exc:\n"
            '            raise NodeHatasi("model yanıt vermedi")'
        )
        with tempfile.TemporaryDirectory() as tmp:
            yol = node_dosyasi(tmp, "kirilgan", govde)
            defter = NodeDefteri()
            defter.klasoru_tara(Path(tmp))
            y = NodeYurutucu(
                proje_kok=KOK, model_client=PatlayanModel(), zaman_asimi=10
            )
            sonuc = y.calistir(defter.bul("kirilgan"), yol)
            self.assertEqual(sonuc.hata_turu, "node_hatasi")


class TestEszamanlilik(unittest.TestCase):
    """B-05: kilit akışın kendisinde; iki ön yüz aynı kilidi paylaşır."""

    class YavasModel:
        def send(self, messages, on_token=None, agirlik="hafif"):
            time.sleep(0.01)
            return "cevap"

    def test_history_stays_consistent_under_concurrency(self):
        sm = SessionMemory()
        pipe = Pipeline(self.YavasModel(), sm)
        hatalar = []

        def calis(i):
            try:
                pipe.handle(f"mesaj-{i}")
            except Exception as exc:  # noqa: BLE001
                hatalar.append(exc)

        isler = [threading.Thread(target=calis, args=(i,)) for i in range(12)]
        for t in isler:
            t.start()
        for t in isler:
            t.join()

        self.assertEqual(hatalar, [])
        roller = [m["role"] for m in sm.as_list()]
        self.assertEqual(len(roller), 24)
        for i in range(0, len(roller), 2):
            self.assertEqual(roller[i], "user")
            self.assertEqual(roller[i + 1], "assistant")

    def test_ui_shares_the_pipeline_lock(self):
        from core.arayuz import Arayuz

        pipe = Pipeline(self.YavasModel(), SessionMemory())
        arayuz = Arayuz(pipeline=pipe, node_defteri=NodeDefteri(), port=0)
        self.assertIs(arayuz._kilit, pipe.kilit)


if __name__ == "__main__":
    unittest.main()
