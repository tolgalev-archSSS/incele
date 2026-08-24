"""
Hazır çözüm araştırması, tür belirleme ve türe göre teslim testleri.

Ağ çağrısı yapılmaz: arama kaynağı taklit edilir.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.arastirma import Aday, Arastirmaci, GitHubKaynagi  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_deneme import NodeDenemesi  # noqa: E402
from core.node_uretim import UretimHatti, _parca_turu_coz  # noqa: E402
from core.node_yazar import NodeYazar  # noqa: E402

KOK = Path(__file__).resolve().parent.parent

IYI_KOD = (
    "    def calistir(self, girdi, baglam) -> str:\n"
    '        return girdi.parametre("a")\n'
)


def tasarim(ad):
    return {
        "ad": ad,
        "tetik_ifadesi": "X gerektiğinde.",
        "aciklama": "deneme",
        "agirlik": "hafif",
        "gerekce": "tek adım, tek kaynak, dallanma yok",
        "tur": "plugin",
        "menu": "",
        "etiket": "",
        "parametreler": {"a": "girdi"},
        "ek_importlar": [],
        "calistir_kodu": IYI_KOD,
    }


class SahteKaynak:
    ad = "sahte"

    def __init__(self, adaylar=None, patlat=False):
        self._adaylar = adaylar or []
        self.patlat = patlat
        self.sorgular = []

    def ara(self, sorgu, adet=5):
        self.sorgular.append(sorgu)
        if self.patlat:
            raise RuntimeError("ağ yok")
        return list(self._adaylar)


# --------------------------------------------------------------------- #
# Araştırma
# --------------------------------------------------------------------- #
class TestArastirma(unittest.TestCase):
    def _adaylar(self):
        return [
            Aday(ad="a/populer", link="l1", yildiz=5000, guncelleme="2026-07-01T00:00:00Z"),
            Aday(ad="b/orta", link="l2", yildiz=300, guncelleme="2026-06-01T00:00:00Z"),
            Aday(ad="c/eski", link="l3", yildiz=9000, guncelleme="2019-01-01T00:00:00Z"),
        ]

    def test_results_are_ranked_and_capped(self):
        kaynak = SahteKaynak(self._adaylar())
        sonuc = Arastirmaci([kaynak]).arastir("bir şey")
        self.assertLessEqual(len(sonuc.adaylar), 5)
        self.assertEqual(sonuc.adaylar[0].ad, "a/populer")

    def test_stale_repo_falls_behind_despite_more_stars(self):
        """Yıldız tek başına yanıltıcı: terk edilmiş ama popüler depolar."""
        sonuc = Arastirmaci([SahteKaynak(self._adaylar())]).arastir("bir şey")
        adlar = [a.ad for a in sonuc.adaylar]
        self.assertGreater(adlar.index("c/eski"), adlar.index("a/populer"))
        self.assertTrue(sonuc.adaylar[-1].yasli_mi)

    def test_duplicates_are_removed(self):
        tekrar = [Aday(ad="x", link="ayni"), Aday(ad="x2", link="ayni")]
        sonuc = Arastirmaci([SahteKaynak(tekrar)]).arastir("bir şey")
        self.assertEqual(len(sonuc.adaylar), 1)

    def test_empty_result_is_reported_not_hidden(self):
        """Kural setindeki açık: 'aradım, yoktu' demek gerekir."""
        sonuc = Arastirmaci([SahteKaynak([])]).arastir("bir şey")
        self.assertTrue(sonuc.bos)
        self.assertIn("BULUNAMADI", sonuc.rapor())
        self.assertIn("sıfırdan yazılacak", sonuc.rapor())

    def test_every_search_is_logged(self):
        kaynak = SahteKaynak(self._adaylar())
        sonuc = Arastirmaci([kaynak]).arastir("bir şey")
        self.assertTrue(sonuc.log)
        for adim in sonuc.log:
            self.assertTrue(adim.sorgu, "sorgu logda görünmeli")
            self.assertTrue(adim.amac)
        self.assertIn("Sorgu:", sonuc.log_metni())

    def test_source_failure_does_not_crash(self):
        sonuc = Arastirmaci([SahteKaynak(patlat=True)]).arastir("bir şey")
        self.assertTrue(sonuc.bos)
        self.assertTrue(any("hata" in a.sonuc for a in sonuc.log))

    def test_no_source_is_an_honest_message(self):
        sonuc = Arastirmaci([]).arastir("bir şey")
        self.assertTrue(sonuc.bos)
        self.assertIn("arama kaynağı yok", sonuc.hata)

    def test_deep_search_makes_more_queries(self):
        kaynak = SahteKaynak(self._adaylar())

        class M:
            def decide(self, prompt, agirlik="hafif"):
                return json.dumps({"sorgular": ["a", "b", "c", "d"]})

        Arastirmaci([kaynak], model_client=M()).arastir("bir şey", derin=True)
        derin_sayi = len(kaynak.sorgular)

        kaynak2 = SahteKaynak(self._adaylar())
        Arastirmaci([kaynak2], model_client=M()).arastir("bir şey", derin=False)
        self.assertGreater(derin_sayi, len(kaynak2.sorgular))

    def test_query_is_keywords_not_a_question(self):
        """Arama motorları soruya değil kelime örtüşmesine göre çalışır."""
        kaynak = SahteKaynak([])
        Arastirmaci([kaynak]).arastir("ekran görüntüsündeki yazıyı metne çeviren araç")
        self.assertNotIn("?", kaynak.sorgular[0])

    def test_scoring_uses_numbers_when_available(self):
        satir = Aday(ad="x", yildiz=1234).satir(1)
        self.assertIn("1234 yıldız", satir)

    def test_scoring_falls_back_to_quality_labels(self):
        """Rakam yoksa uydurma puan verilmez."""
        satir = Aday(ad="x", yildiz=0).satir(1)
        self.assertNotIn("/5", satir)
        self.assertIn("aday", satir.lower())


# --------------------------------------------------------------------- #
# Tür belirleme
# --------------------------------------------------------------------- #
class TestTurBelirleme(unittest.TestCase):
    def test_known_types_pass_through(self):
        for tur in ("node", "organ", "plugin"):
            self.assertEqual(_parca_turu_coz(tur), tur)

    def test_unknown_type_falls_back_to_node(self):
        for deger in ("mod", "", None, "ORGAN!"):
            self.assertEqual(_parca_turu_coz(deger), "node")

    def test_case_is_ignored(self):
        self.assertEqual(_parca_turu_coz("ORGAN"), "organ")

    def _hat(self, tmp, tur, ad):
        class M:
            def decide(self, prompt, agirlik="hafif"):
                return json.dumps(
                    {
                        "isler": [
                            {
                                "ad": ad,
                                "aciklama": "deneme",
                                "parca_turu": tur,
                                "tur_gerekce": "gerekçe",
                                "durum": "yok",
                            }
                        ]
                    }
                )

            def send(self, m, on_token=None, agirlik="hafif"):
                return json.dumps(tasarim(ad), ensure_ascii=False)

        kok = Path(tmp)
        nodes = kok / "nodes"
        nodes.mkdir()
        model = M()
        return UretimHatti(
            node_yazar=NodeYazar(nodes_kok=nodes, model_client=model, dogrudan=True),
            node_defteri=NodeDefteri(),
            deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=10),
            model_client=model,
            proje_kok=kok,
        ), kok

    def test_type_reaches_the_user_facing_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, _ = self._hat(tmp, "organ", "ekran_izle")
            hat.basla("ekranı izleyen bir şey")
            self.assertEqual(hat.isler[0].parca_turu, "organ")
            self.assertTrue(hat.isler[0].tur_gerekce)

    def test_organ_is_delivered_to_the_organ_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, kok = self._hat(tmp, "organ", "ekran_izle")
            hat.basla("x")
            hat.cevapla({})
            sonuc = hat.onayla().sonuclar[0]

            self.assertTrue(sonuc.basarili)
            self.assertEqual(sonuc.hedef_klasor, "organlar")
            self.assertTrue((kok / "organlar" / "ekran_izle.py").is_file())
            self.assertEqual(list((kok / "nodes").glob("*.py")), [])

    def test_plugin_is_delivered_to_the_plugin_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, kok = self._hat(tmp, "plugin", "ders_asistani")
            hat.basla("x")
            hat.cevapla({})
            sonuc = hat.onayla().sonuclar[0]
            self.assertEqual(sonuc.hedef_klasor, "pluginler")
            self.assertTrue((kok / "pluginler" / "ders_asistani.py").is_file())

    def test_node_stays_in_nodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, kok = self._hat(tmp, "node", "kelime_say")
            hat.basla("x")
            hat.cevapla({})
            sonuc = hat.onayla().sonuclar[0]
            self.assertEqual(sonuc.parca_turu, "node")
            self.assertTrue((kok / "nodes" / "kelime_say.py").is_file())


# --------------------------------------------------------------------- #
# GitHub kaynağı — biçim dönüşümü (ağa çıkmadan)
# --------------------------------------------------------------------- #
class TestGitHubBicimi(unittest.TestCase):
    def test_repo_fields_are_mapped(self):
        ham = {
            "items": [
                {
                    "full_name": "a/b",
                    "html_url": "https://github.com/a/b",
                    "description": "bir şey yapar",
                    "stargazers_count": 42,
                    "pushed_at": "2026-01-01T00:00:00Z",
                    "license": {"spdx_id": "MIT"},
                    "language": "Python",
                }
            ]
        }

        import io
        import json as _json
        from unittest.mock import patch

        with patch("urllib.request.urlopen") as sahte:
            sahte.return_value.__enter__ = lambda s: io.StringIO(_json.dumps(ham))
            sahte.return_value.__exit__ = lambda *a: None
            adaylar = GitHubKaynagi().ara("deneme")

        self.assertEqual(adaylar[0].ad, "a/b")
        self.assertEqual(adaylar[0].yildiz, 42)
        self.assertEqual(adaylar[0].lisans, "MIT")


# --------------------------------------------------------------------- #
# Arayüzden Node yazma
# --------------------------------------------------------------------- #
class TestArayuzdenUretim(unittest.TestCase):
    IYI = (
        "    def calistir(self, girdi, baglam) -> str:\n"
        '        return girdi.parametre("a")\n'
    )

    class Model:
        def __init__(self, tur="node"):
            self.tur = tur

        def decide(self, prompt, agirlik="hafif"):
            return json.dumps(
                {
                    "isler": [
                        {
                            "ad": "kelime_say",
                            "aciklama": "Kelime sayar",
                            "parca_turu": self.tur,
                            "tur_gerekce": "girdi alır çıktı üretir",
                            "durum": "yok",
                        }
                    ]
                }
            )

        def send(self, m, on_token=None, agirlik="hafif"):
            return json.dumps(tasarim("kelime_say"), ensure_ascii=False)

    class SahteKaynak:
        ad = "sahte"

        def ara(self, sorgu, adet=5):
            # Alaka filtresi devrede: aday istekle kök paylaşmalı.
            return [
                Aday(
                    ad="biri/kelime-sayar",
                    link="l",
                    yildiz=900,
                    aciklama="kelime sayan hazır araç",
                )
            ]

    def _arayuz(self, tmp, tur="node", kaynak=True):
        from core.arayuz import Arayuz
        from core.config import Config
        from core.pipeline import Pipeline
        from core.session_memory import SessionMemory

        kok = Path(tmp)
        nodes = kok / "nodes"
        nodes.mkdir()
        model = self.Model(tur)
        hat = UretimHatti(
            node_yazar=NodeYazar(nodes_kok=nodes, model_client=model, dogrudan=True),
            node_defteri=NodeDefteri(),
            deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=10),
            model_client=model,
            arastirmaci=Arastirmaci([self.SahteKaynak()]) if kaynak else None,
            proje_kok=kok,
        )
        cfg = Config()
        cfg.ayarlar_path = kok / "ayarlar.yaml"
        return Arayuz(
            pipeline=Pipeline(model, SessionMemory()),
            node_defteri=NodeDefteri(),
            config=cfg,
            uretim_hatti=hat,
            port=0,
        ), kok

    def test_analysis_returns_jobs_with_their_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            c = arayuz.uretim_basla("kelime sayan bir şey")
            self.assertEqual(c["asama"], "sorular")
            self.assertEqual(c["isler"][0]["tur"], "node")
            self.assertTrue(c["isler"][0]["tur_gerekce"])

    def test_ready_made_solutions_are_offered_when_deep(self):
        """Küçük işte arama atlanır; 'derin ara' işaretliyse yapılır."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            c = arayuz.uretim_basla("kelime sayan bir şey", derin=True)
            self.assertFalse(c["arastirma"]["bos"])
            self.assertEqual(c["arastirma"]["adaylar"][0]["ad"], "biri/kelime-sayar")

    def test_small_job_skips_the_search(self):
        """Satır sayan bir Node için internete çıkmak yalnızca yavaşlatır."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            c = arayuz.uretim_basla("kelime sayan bir şey")
            self.assertIsNone(c["arastirma"])

    def test_writing_produces_a_working_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, kok = self._arayuz(tmp)
            arayuz.uretim_basla("kelime sayan bir şey")
            c = arayuz.uretim_onayla({"ornek": "bir iki"})
            self.assertEqual(c["asama"], "bitti")
            sonuc = c["sonuclar"][0]
            self.assertTrue(sonuc["basarili"])
            self.assertEqual(sonuc["klasor"], "nodes")
            self.assertTrue((kok / "nodes" / "kelime_say.py").is_file())

    def test_organ_is_delivered_to_its_own_folder(self):
        """Kullanıcı türü bilmez; sistem belirler ve doğru klasöre koyar."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, kok = self._arayuz(tmp, tur="organ")
            arayuz.uretim_basla("ekranı izleyen bir şey")
            c = arayuz.uretim_onayla({})
            self.assertEqual(c["sonuclar"][0]["klasor"], "organlar")
            self.assertTrue((kok / "organlar" / "kelime_say.py").is_file())

    def test_choosing_a_ready_solution_changes_the_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            arayuz.uretim_basla("kelime sayan bir şey", derin=True)
            arayuz.uretim_onayla({}, hazir_aday=1)
            self.assertIn("SARMALA", arayuz.uretim_hatti.istek)

    def test_multiple_candidates_can_be_chosen(self):
        """Kullanıcı '1 ve 3' diyebilmeli, tek seçime zorlanmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            arayuz.uretim_basla("kelime sayan bir şey", derin=True)
            arayuz.uretim_onayla({}, hazir_aday=[1])
            self.assertIn("SARMALA", arayuz.uretim_hatti.istek)

    def test_no_questions_are_asked_anymore(self):
        """Örnek girdi artık kullanıcıdan istenmiyor, model üretiyor."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            c = arayuz.uretim_basla("kelime sayan bir şey")
            self.assertEqual(c["sorular"], [])

    def test_empty_request_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp)
            self.assertIn("hata", arayuz.uretim_basla("   "))

    def test_works_without_a_search_source(self):
        """Arama bir kolaylıktır, ön koşul değil."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _ = self._arayuz(tmp, kaynak=False)
            c = arayuz.uretim_basla("kelime sayan bir şey")
            self.assertEqual(c["asama"], "sorular")
            self.assertIsNone(c["arastirma"])


class TestAlakaFiltresi(unittest.TestCase):
    """
    Canlı kullanımda "bilgisayarı kontrol eden sistem" isteğine WinSCP,
    bir Nginx DDoS betiği ve bir yatak ısıtıcısı uygulaması döndü.
    Arama motoru her zaman bir şey döndürür — alakasız olsa bile.
    """

    ADAYLAR = [
        Aday(ad="winscp/winscp", aciklama="file manager SFTP FTP", yildiz=3746),
        Aday(ad="x/anti-ddos", aciklama="Anti-DDoS script for Nginx", yildiz=1616),
        Aday(ad="y/mattress", aciklama="control Eight Sleep mattresses", yildiz=168),
        Aday(
            ad="AutoHotkey/AutoHotkey",
            aciklama="desktop automation scripting control",
            yildiz=9000,
        ),
    ]

    class Kaynak:
        ad = "k"

        def __init__(self, adaylar):
            self._adaylar = adaylar

        def ara(self, sorgu, adet=5):
            return list(self._adaylar)

    def test_unrelated_results_are_dropped(self):
        sonuc = Arastirmaci([self.Kaynak(self.ADAYLAR)]).arastir(
            "bilgisayarı kontrol eden desktop automation sistemi"
        )
        adlar = [a.ad for a in sonuc.adaylar]
        self.assertIn("AutoHotkey/AutoHotkey", adlar)
        self.assertNotIn("winscp/winscp", adlar)
        self.assertNotIn("y/mattress", adlar)

    def test_everything_dropped_is_reported_as_empty(self):
        sonuc = Arastirmaci([self.Kaynak(self.ADAYLAR[:3])]).arastir(
            "desktop automation control"
        )
        self.assertTrue(sonuc.bos)
        self.assertIn("BULUNAMADI", sonuc.rapor())


class TestZatenVar(unittest.TestCase):
    """
    Canlı kullanımda "panoyu izleyen bir şey" istendi, sistem "zaten
    var" dedi ama ekranda hâlâ 'Yaz' düğmesi duruyordu — kullanıcı
    basana kadar durumu anlamıyordu.
    """

    class Model:
        def decide(self, prompt, agirlik="hafif"):
            return json.dumps(
                {
                    "isler": [
                        {
                            "ad": "pano_izleyici",
                            "aciklama": "Pano izler",
                            "parca_turu": "organ",
                            "durum": "var",
                            "mevcut": "pano_izleyici",
                        }
                    ]
                }
            )

        def send(self, m, on_token=None, agirlik="hafif"):
            return "{}"

    class Kaynak:
        ad = "k"

        def __init__(self):
            self.cagri = 0

        def ara(self, sorgu, adet=5):
            self.cagri += 1
            return []

    def _hat(self, tmp):
        from core.node import Node

        node = type(
            "N",
            (Node,),
            dict(
                ad="pano_izleyici",
                tetik_ifadesi="Pano izlemek gerektiğinde.",
                aciklama="x",
                agirlik="hafif",
                gerekce="tek adım, tek kaynak",
                parametreler={},
                calistir=lambda self, g, b: "x",
            ),
        )()
        defter = NodeDefteri()
        defter.kaydet(node)
        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        model = self.Model()
        kaynak = self.Kaynak()
        hat = UretimHatti(
            node_yazar=NodeYazar(nodes_kok=nodes, model_client=model, dogrudan=True),
            node_defteri=defter,
            deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=10),
            model_client=model,
            arastirmaci=Arastirmaci([kaynak]),
            proje_kok=Path(tmp),
        )
        return hat, kaynak

    def test_says_it_already_exists_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, _ = self._hat(tmp)
            durum = hat.basla("panoyu sürekli izleyen bir şey")
            self.assertEqual(durum.asama, "iptal")
            self.assertIn("zaten", durum.mesaj.lower())
            self.assertIn("pano_izleyici", durum.mesaj)

    def test_existing_parts_are_listed(self):
        """Kullanıcı NEYİN var olduğunu görmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, _ = self._hat(tmp)
            durum = hat.basla("panoyu izleyen bir şey")
            self.assertTrue(durum.isler)
            self.assertEqual(durum.isler[0].mevcut, "pano_izleyici")

    def test_no_search_when_nothing_to_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, kaynak = self._hat(tmp)
            hat.basla("panoyu izleyen bir şey")
            hat.arastir(derin=True)
            self.assertEqual(kaynak.cagri, 0, "yazacak şey yokken aranmamalı")


class TestSohbetIcSesi(unittest.TestCase):
    def test_chat_also_shows_progress(self):
        """
        Sohbette iç ses yoktu: model 20 saniye düşünürken ekranda
        hiçbir şey olmuyordu.
        """
        from core.gunluk import Gunluk
        from core.olay_akisi import OlayAkisi
        from core.pipeline import Pipeline
        from core.session_memory import SessionMemory

        class M:
            hafif_model = "deneme-model"

            def send(self, m, on_token=None, agirlik="hafif"):
                return "cevap"

        with tempfile.TemporaryDirectory() as tmp:
            akis = OlayAkisi()
            pipe = Pipeline(M(), SessionMemory(), gunluk=Gunluk(Path(tmp), akis=akis))
            pipe.handle("merhaba")

            turler = [o["tur"] for o in akis.sonrasi(0)["olaylar"]]
            self.assertIn("adim", turler, "sohbette ilerleme sinyali olmalı")
            metinler = " ".join(o["metin"] for o in akis.sonrasi(0)["olaylar"])
            self.assertIn("deneme-model", metinler)


if __name__ == "__main__":
    unittest.main()
