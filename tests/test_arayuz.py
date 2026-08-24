"""
Arayüz testleri — parametre türleri, menü üretimi, sunucu.

Model çağrılmaz. Sunucu gerçekten ayağa kaldırılır (127.0.0.1, rastgele
port) ve HTTP üzerinden konuşulur.
"""

import json
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import parametre  # noqa: E402
from core.arayuz import Arayuz  # noqa: E402
from core.node import MOD, Node  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.pipeline import Pipeline  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402


class SahteModel:
    def send(self, messages, on_token=None, agirlik="hafif"):
        return "model cevabı"


def node_yap(ad, **alanlar):
    temel = dict(
        ad=ad,
        tetik_ifadesi=f"{ad} gerektiğinde.",
        aciklama=f"{ad} açıklaması",
        agirlik="hafif",
        gerekce="tek adım, tek kaynak, dallanma yok",
        parametreler={},
        calistir=lambda self, g, b: f"{ad} tamam",
    )
    temel.update(alanlar)
    return type("N", (Node,), temel)()


# --------------------------------------------------------------------- #
# Parametre türleri
# --------------------------------------------------------------------- #
class TestParametre(unittest.TestCase):
    def test_short_form_still_works(self):
        p = parametre.coz({"metin": "özetlenecek metin"})
        self.assertEqual(len(p), 1)
        self.assertEqual(p[0].tur, parametre.METIN)
        self.assertEqual(p[0].aciklama, "özetlenecek metin")
        self.assertTrue(p[0].zorunlu)

    def test_long_form_carries_type(self):
        p = parametre.coz(
            {"resim": {"aciklama": "işlenecek resim", "tur": "dosya",
                       "zorunlu": False}}
        )[0]
        self.assertEqual(p.tur, parametre.DOSYA)
        self.assertFalse(p.zorunlu)

    def test_choice_requires_options(self):
        sorunlar = parametre.denetle({"kip": {"aciklama": "kip", "tur": "secim"}})
        self.assertTrue(any("secenekler" in s for s in sorunlar))

    def test_choice_with_options_is_valid(self):
        self.assertEqual(
            parametre.denetle(
                {"kip": {"aciklama": "kip", "tur": "secim",
                         "secenekler": ["a", "b"]}}
            ),
            [],
        )

    def test_unknown_type_is_rejected(self):
        sorunlar = parametre.denetle({"x": {"aciklama": "x", "tur": "renk"}})
        self.assertTrue(any("geçersiz" in s for s in sorunlar))

    def test_mixed_forms_in_one_node(self):
        self.assertEqual(
            parametre.denetle(
                {"a": "düz açıklama", "b": {"aciklama": "b", "tur": "sayi"}}
            ),
            [],
        )

    def test_registry_rejects_bad_parameter_spec(self):
        defter = NodeDefteri()
        self.assertFalse(
            defter.kaydet(node_yap("kotu", parametreler={"k": {"tur": "secim"}}))
        )
        self.assertIn("secenekler", defter.redler[0].sebep)


# --------------------------------------------------------------------- #
# Menü: yalnızca "beni göster" diyen Node
# --------------------------------------------------------------------- #
class TestMenu(unittest.TestCase):
    def _arayuz(self, nodelar):
        defter = NodeDefteri()
        for n in nodelar:
            defter.kaydet(n)
        pipe = Pipeline(SahteModel(), SessionMemory())
        return Arayuz(pipeline=pipe, node_defteri=defter, port=0)

    def test_node_without_menu_is_hidden(self):
        a = self._arayuz([node_yap("gizli")])
        self.assertEqual(a.menuler(), [])
        self.assertEqual(a.durum()["gizli_nodelar"], ["gizli"])

    def test_node_with_menu_appears(self):
        a = self._arayuz([node_yap("resim", menu="Ressam", etiket="Resim Üret")])
        menuler = a.menuler()
        self.assertEqual(menuler[0]["baslik"], "Ressam")
        self.assertEqual(menuler[0]["nodelar"][0]["etiket"], "Resim Üret")

    def test_label_defaults_to_name(self):
        a = self._arayuz([node_yap("resim", menu="Ressam")])
        self.assertEqual(a.menuler()[0]["nodelar"][0]["etiket"], "resim")

    def test_nodes_are_grouped_by_menu(self):
        a = self._arayuz(
            [
                node_yap("a", menu="Ressam"),
                node_yap("b", menu="Araçlar"),
                node_yap("c", menu="Ressam"),
            ]
        )
        basliklar = [m["baslik"] for m in a.menuler()]
        self.assertEqual(basliklar, ["Araçlar", "Ressam"])

    def test_a_mod_cannot_be_put_in_a_menu(self):
        defter = NodeDefteri()
        self.assertFalse(defter.kaydet(node_yap("m", tur=MOD, menu="Araçlar")))
        self.assertIn("mod", defter.redler[0].sebep)

    def test_menu_exposes_parameter_types(self):
        a = self._arayuz(
            [
                node_yap(
                    "resim",
                    menu="Ressam",
                    parametreler={
                        "tarif": {"aciklama": "ne çizilsin", "tur": "uzunmetin"},
                        "kip": {"aciklama": "kip", "tur": "secim",
                                "secenekler": ["hızlı", "kaliteli"]},
                    },
                )
            ]
        )
        alanlar = {p["ad"]: p for p in a.menuler()[0]["nodelar"][0]["parametreler"]}
        self.assertEqual(alanlar["tarif"]["tur"], "uzunmetin")
        self.assertEqual(alanlar["kip"]["secenekler"], ["hızlı", "kaliteli"])

    def test_menu_plugin_ozel_arayuzu_dogru_bildirir(self):
        """
        Bölüm 71 — `menuler()` (sol paneli besleyen fonksiyon) bir ara
        `ozel_arayuz` alanını hiç göndermiyordu; yalnızca ayrı bir
        listeleme fonksiyonu gönderiyordu. Sonuç: frontend'in popup
        tetikleyicisi (`node.tur === "plugin" && node.ozel_arayuz`)
        HİÇBİR ZAMAN gerçek olamazdı — Bölüm 66'nın popup'ı sol
        panelden asla tetiklenemezdi. Bu test o alanı kilitliyor.
        """
        from core.parca_defteri import ParcaDefteri, PluginKaydi
        from core.plugin import Plugin

        def plugin_yap(ad, **alanlar):
            temel = dict(
                ad=ad, baslik=ad, aciklama="", menu="Araçlar",
                gerekli_nodelar=[], parametreler={},
                calistir=lambda self, g, b: "x",
            )
            temel.update(alanlar)
            return type("P", (Plugin,), temel)()

        pd = ParcaDefteri()
        ozel = plugin_yap("ozel", arayuz_dosyasi="ozel.html")
        normal = plugin_yap("normal")
        pd.pluginler["ozel"] = PluginKaydi(
            ad="ozel", plugin=ozel, yol="test", eksik_nodelar=[]
        )
        pd.pluginler["normal"] = PluginKaydi(
            ad="normal", plugin=normal, yol="test", eksik_nodelar=[]
        )

        pipe = Pipeline(SahteModel(), SessionMemory())
        a = Arayuz(
            pipeline=pipe, node_defteri=NodeDefteri(), parca_defteri=pd, port=0
        )

        girisler = {n["ad"]: n for n in a.menuler()[0]["nodelar"]}
        self.assertTrue(girisler["ozel"]["ozel_arayuz"])
        self.assertFalse(girisler["normal"]["ozel_arayuz"])


# --------------------------------------------------------------------- #
# Sunucu
# --------------------------------------------------------------------- #
class TestSunucu(unittest.TestCase):
    def setUp(self):
        defter = NodeDefteri()
        defter.kaydet(
            node_yap(
                "resim",
                menu="Ressam",
                etiket="Resim Üret",
                parametreler={"tarif": "ne çizilsin"},
                calistir=lambda self, g, b: "çizildi: " + g.parametre("tarif"),
            )
        )
        defter.kaydet(node_yap("gizli"))
        self.pipe = Pipeline(SahteModel(), SessionMemory())
        self.arayuz = Arayuz(pipeline=self.pipe, node_defteri=defter, port=8899)
        self.arayuz.baslat()

    def tearDown(self):
        self.arayuz.durdur()

    def _cagir(self, yol, govde=None, jeton=True):
        url = f"http://127.0.0.1:{self.arayuz.port}{yol}"
        if jeton:
            url += f"?jeton={self.arayuz.jeton}"
        veri = json.dumps(govde).encode() if govde is not None else None
        istek = urllib.request.Request(
            url, data=veri, headers={"Content-Type": "application/json"}
        )
        return json.loads(urllib.request.urlopen(istek, timeout=5).read())

    def test_status_lists_menus_and_hidden_nodes(self):
        durum = self._cagir("/api/durum")
        self.assertEqual(durum["menuler"][0]["baslik"], "Ressam")
        self.assertEqual(durum["gizli_nodelar"], ["gizli"])

    def test_running_a_node_from_the_ui(self):
        c = self._cagir("/api/node", {"ad": "resim", "parametreler": {"tarif": "kedi"}})
        self.assertEqual(c["cikti"], "çizildi: kedi")

    def test_chat_goes_through_the_pipeline(self):
        self.assertEqual(self._cagir("/api/sohbet", {"mesaj": "selam"})["cevap"],
                         "model cevabı")

    def test_missing_parameter_returns_a_clear_error(self):
        c = self._cagir("/api/node", {"ad": "resim", "parametreler": {}})
        self.assertIn("hata", c)
        self.assertIn("tarif", c["hata"])

    def test_unknown_node_is_reported(self):
        c = self._cagir("/api/node", {"ad": "yok_boyle", "parametreler": {}})
        self.assertIn("hata", c)

    def test_request_without_token_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._cagir("/api/durum", jeton=False)
        self.assertEqual(ctx.exception.code, 403)

    def test_page_without_token_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(
                f"http://127.0.0.1:{self.arayuz.port}/", timeout=5
            )
        self.assertEqual(ctx.exception.code, 403)

    def test_page_is_served_with_token(self):
        url = f"http://127.0.0.1:{self.arayuz.port}/?jeton={self.arayuz.jeton}"
        sayfa = urllib.request.urlopen(url, timeout=5).read().decode("utf-8")
        self.assertIn("GÖVDE", sayfa)
        self.assertNotIn("__JETON__", sayfa, "jeton yer tutucusu doldurulmalı")

    def test_server_only_binds_to_localhost(self):
        self.assertEqual(self.arayuz.host, "127.0.0.1")


# --------------------------------------------------------------------- #
# Oturum günlüğü
# --------------------------------------------------------------------- #
class TestGunluk(unittest.TestCase):
    def test_new_file_per_session_named_by_date_and_time(self):
        import tempfile
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            g = Gunluk(Path(tmp))
            self.assertTrue(g.acik)
            self.assertTrue(g.yol.is_file())
            self.assertRegex(g.yol.name, r"^\d{4}-\d{2}-\d{2}_\d{4}(_\d+)?\.md$")

    def test_second_session_does_not_overwrite_the_first(self):
        import tempfile
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            birinci = Gunluk(Path(tmp))
            birinci.kullanici("ilk oturum")
            ikinci = Gunluk(Path(tmp))
            self.assertNotEqual(birinci.yol, ikinci.yol)
            self.assertIn("ilk oturum", birinci.yol.read_text(encoding="utf-8"))

    def test_events_are_timestamped(self):
        import re as _re
        import tempfile
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            g = Gunluk(Path(tmp))
            g.kullanici("soru")
            g.govde("cevap")
            g.komut("/durum")
            g.olay("node çalıştı")
            g.hata("bir şey patladı")
            g.kapat()
            metin = g.yol.read_text(encoding="utf-8")
            for parca in ("soru", "cevap", "/durum", "node çalıştı", "bir şey patladı"):
                self.assertIn(parca, metin)
            self.assertGreaterEqual(len(_re.findall(r"\d{2}:\d{2}:\d{2}", metin)), 5)
            self.assertIn("Bitiş:", metin)

    def test_long_entries_are_trimmed(self):
        import tempfile
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            g = Gunluk(Path(tmp))
            g.govde("A" * 20000)
            metin = g.yol.read_text(encoding="utf-8")
            self.assertLess(len(metin), 10000)
            self.assertIn("karakter)", metin)

    def test_unwritable_journal_does_not_break_the_body(self):
        """Kayıt aracı, kaydettiği şeyi bozmamalı."""
        import tempfile
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            # Bir DOSYAyı klasör olarak kullanmaya çalış: root olsan bile
            # oluşturulamaz. ("olmayan yol" root'ta oluşturulabildiği için
            # yetersiz bir kurguydu.)
            engel = Path(tmp) / "dosya"
            engel.write_text("x", encoding="utf-8")
            g = Gunluk(engel / "gunluk")
            self.assertFalse(g.acik)
            g.kullanici("bir şey")   # patlamamalı
            g.govde("cevap")
            g.kapat()

    def test_pipeline_records_both_sides(self):
        import tempfile
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            g = Gunluk(Path(tmp))
            pipe = Pipeline(SahteModel(), SessionMemory(), gunluk=g)
            pipe.handle("merhaba")
            metin = g.yol.read_text(encoding="utf-8")
            self.assertIn("merhaba", metin)
            self.assertIn("model cevabı", metin)


# --------------------------------------------------------------------- #
# Mikrofon organı
# --------------------------------------------------------------------- #
class TestMikrofon(unittest.TestCase):
    def test_organ_is_registered(self):
        from core.girdi import KAYIT

        self.assertIn("mikrofon", KAYIT)

    def test_organ_can_be_created_without_audio_libraries(self):
        """Nesne oluşmak için ses kütüphanesi gerekmemeli."""
        from core.girdi import organ_olustur

        organ = organ_olustur("mikrofon")
        self.assertIsNotNone(organ)
        self.assertEqual(organ.ad, "mikrofon")

    def test_missing_dependency_is_reported_not_swallowed(self):
        """Eksik bağımlılık NE eksik olduğunu söylemeli."""
        from core.organlar.mikrofon import Eksik, MikrofonOrgani

        try:
            MikrofonOrgani.bagimliliklari_dene()
        except Eksik as exc:
            self.assertTrue(str(exc), "sebep boş olmamalı")
        except Exception as exc:  # kütüphane var ama donanım yok
            self.assertTrue(str(exc))

    def test_organ_follows_the_input_organ_contract(self):
        from core.girdi import GirdiOrgani
        from core.organlar.mikrofon import MikrofonOrgani

        self.assertTrue(issubclass(MikrofonOrgani, GirdiOrgani))
        organ = MikrofonOrgani()
        organ.durdur()   # başlatılmadan durdurmak patlamamalı

    def test_broken_organ_does_not_stop_the_input_door(self):
        """Bir organ patlarsa diğerleri ve terminal çalışmaya devam eder."""
        from core.girdi import GirdiKapisi, GirdiOrgani

        class Patlayan(GirdiOrgani):
            ad = "patlayan"

            def baslat(self, gonder):
                raise RuntimeError("ses kartı yok")

        class Calisan(GirdiOrgani):
            ad = "calisan"

            def baslat(self, gonder):
                gonder("yine de geldim")

        kapi = GirdiKapisi()
        kapi.organ_ekle(Patlayan())
        kapi.organ_ekle(Calisan())
        kapi.baslat()
        self.assertEqual(kapi.al(lambda: _bloklayan()), "yine de geldim")
        kapi.durdur()


def _bloklayan():
    import time

    time.sleep(30)
    return ""


# --------------------------------------------------------------------- #
# Tarayıcı sekmesi
# --------------------------------------------------------------------- #
class TestTarayiciSekmesi(unittest.TestCase):
    """
    Testler arayüzü defalarca ayağa kaldırıyor; `baslat()` sekme
    açarsa tek bir test koşusunda dokuz sekme açılıyordu. Sekme açmak
    bir KULLANICI eylemidir.
    """

    def test_starting_the_server_does_not_open_a_tab(self):
        from unittest.mock import patch

        pipe = Pipeline(SahteModel(), SessionMemory())
        arayuz = Arayuz(pipeline=pipe, node_defteri=NodeDefteri(), port=0)
        with patch("webbrowser.open_new_tab") as sahte:
            arayuz.baslat()
            arayuz.durdur()
            sahte.assert_not_called()

    def test_explicit_call_does_open_a_tab(self):
        from unittest.mock import patch

        pipe = Pipeline(SahteModel(), SessionMemory())
        arayuz = Arayuz(pipeline=pipe, node_defteri=NodeDefteri(), port=0)
        arayuz.baslat()
        try:
            with patch("webbrowser.open_new_tab") as sahte:
                arayuz.tarayicida_ac()
                sahte.assert_called_once()
        finally:
            arayuz.durdur()

    def test_browser_failure_does_not_break_the_ui(self):
        from unittest.mock import patch

        pipe = Pipeline(SahteModel(), SessionMemory())
        arayuz = Arayuz(pipeline=pipe, node_defteri=NodeDefteri(), port=0)
        arayuz.baslat()
        try:
            with patch("webbrowser.open_new_tab", side_effect=RuntimeError("yok")):
                arayuz.tarayicida_ac()   # patlamamalı
        finally:
            arayuz.durdur()


# --------------------------------------------------------------------- #
# Model ölçümü
# --------------------------------------------------------------------- #
class SahteOlcumMotoru:
    """Her modele farklı davranan sahte sağlayıcı."""

    ad = "sahte"
    PROFIL = {
        "hizli:7b": (0.0, 0.0, True),
        "dusunen:9b": (0.0, 0.5, True),    # sohbette hızlı, JSON'da yavaş
        "bozuk:8b": (0.0, 0.0, False),     # JSON vermiyor
    }

    def modeller(self):
        return list(self.PROFIL)

    def sohbet(self, messages, model, stream=False, on_token=None, zaman_asimi=None):
        import time

        time.sleep(self.PROFIL[model][0])
        return "cevap"

    def karar(self, prompt, model, zaman_asimi=None):
        import time

        p = self.PROFIL[model]
        time.sleep(p[1])
        return '{"adimlar": []}' if p[2] else "json degil"


class SahteOlcumIstemci:
    def __init__(self):
        self.saglayici = SahteOlcumMotoru()

    def list_available(self):
        return self.saglayici.modeller()


class TestModelOlcer(unittest.TestCase):
    def _rapor(self):
        from core.model_olcer import ModelOlcer

        return ModelOlcer(SahteOlcumIstemci()).olc()

    def test_all_models_are_measured(self):
        rapor = self._rapor()
        self.assertEqual(len(rapor.olcumler), 3)

    def test_three_separate_exams(self):
        """Sohbet, karar ve kod ayrı ölçülür — biri iyi diğeri kötü olabilir."""
        rapor = self._rapor()
        dusunen = rapor.bul("dusunen:9b")
        self.assertLess(dusunen.sohbet.sure, dusunen.karar.sure)

    def test_invalid_json_is_detected(self):
        rapor = self._rapor()
        self.assertFalse(rapor.bul("bozuk:8b").karar.gecerli)

    def test_fastest_valid_model_is_recommended_for_light_role(self):
        rapor = self._rapor()
        self.assertEqual(rapor.hafif_oneri, "hizli:7b")

    def test_json_breaking_model_is_never_recommended(self):
        rapor = self._rapor()
        self.assertNotEqual(rapor.hafif_oneri, "bozuk:8b")
        self.assertNotEqual(rapor.agir_oneri, "bozuk:8b")

    def test_unused_models_are_listed_with_reasons(self):
        rapor = self._rapor()
        adlar = [ad for ad, _ in rapor.gereksizler]
        self.assertIn("bozuk:8b", adlar)
        for _, sebep in rapor.gereksizler:
            self.assertTrue(sebep, "gerekçesiz öneri olmamalı")

    def test_recommended_models_are_never_suggested_for_deletion(self):
        rapor = self._rapor()
        adlar = [ad for ad, _ in rapor.gereksizler]
        self.assertNotIn(rapor.hafif_oneri, adlar)
        self.assertNotIn(rapor.agir_oneri, adlar)

    def test_delete_commands_are_shown_not_executed(self):
        from core.model_olcer import silme_komutlari

        komutlar = silme_komutlari(self._rapor())
        self.assertIn("ollama rm", komutlar)
        self.assertIn("#", komutlar, "gerekçe yorum olarak yazılmalı")

    def test_measurement_changes_nothing_by_itself(self):
        """Ölçüm bir tavsiyedir; config'e dokunmaz."""
        from core.config import Config

        cfg = Config()
        onceki = (cfg.hafif_model, cfg.agir_model)
        self._rapor()
        self.assertEqual((cfg.hafif_model, cfg.agir_model), onceki)


if __name__ == "__main__":
    unittest.main()
