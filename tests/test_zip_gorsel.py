"""
Zip akışı, arayüzden gizleme ve görsel desteği testleri.
"""

import base64
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.ayarlar import Ayarlar  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_paket import NodePaketleyici  # noqa: E402
from core.node_yurutucu import NodeYurutucu  # noqa: E402

KOK = Path(__file__).resolve().parent.parent

BASIT_NODE = "\n".join(
    [
        "from core.node import Node",
        "",
        "class Basit(Node):",
        '    ad = "basit"',
        '    tetik_ifadesi = "Basit iş gerektiğinde."',
        '    aciklama = "deneme"',
        '    agirlik = "hafif"',
        '    gerekce = "tek adım, tek kaynak, dallanma yok"',
        '    menu = "Araçlar"',
        "    parametreler = {}",
        "",
        "    def calistir(self, girdi, baglam) -> str:",
        '        return "tamam"',
    ]
)


class ZipTemeli(unittest.TestCase):
    def kur(self, tmp):
        kok = Path(tmp)
        gelen = kok / "nodes"
        kurulu = kok / "nodes_kurulu"
        zipler = kok / "kurulmus_zipler"
        gelen.mkdir()
        pk = NodePaketleyici(
            gelen_kutusu=gelen, kurulu_dizin=kurulu, kurulmus_dizin=zipler
        )
        return pk, gelen, kurulu, zipler

    def zip_koy(self, gelen, ad="basit"):
        yol = gelen / f"{ad}.zip"
        with zipfile.ZipFile(yol, "w") as zf:
            zf.writestr(f"{ad}.py", BASIT_NODE)
        return yol


# --------------------------------------------------------------------- #
# Üç klasörlü zip akışı
# --------------------------------------------------------------------- #
class TestZipAkisi(ZipTemeli):
    def test_installed_zip_leaves_the_inbox(self):
        """Gelen kutusu yalnızca BEKLEYENLERİ göstermeli."""
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu, zipler = self.kur(tmp)
            self.zip_koy(gelen)
            pk.yukle("basit")

            self.assertEqual(list(gelen.glob("*.zip")), [], "zip gelen kutusunda kaldı")
            self.assertTrue((kurulu / "basit.py").is_file())
            self.assertTrue((zipler / "basit.zip").is_file())

    def test_removing_brings_the_zip_back(self):
        """Kullanıcı aynı paketi yeniden indirmek zorunda kalmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu, zipler = self.kur(tmp)
            self.zip_koy(gelen)
            pk.yukle("basit")
            pk.kaldir("basit")

            self.assertTrue((gelen / "basit.zip").is_file())
            self.assertFalse((kurulu / "basit.py").exists())
            self.assertEqual(list(zipler.glob("*.zip")), [])

    def test_reinstall_after_removal_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu, zipler = self.kur(tmp)
            self.zip_koy(gelen)
            pk.yukle("basit")
            pk.kaldir("basit")
            pk.yukle("basit")

            self.assertTrue((kurulu / "basit.py").is_file())
            self.assertTrue((zipler / "basit.zip").is_file())

    def test_plain_py_still_moves_without_a_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu, _ = self.kur(tmp)
            (gelen / "basit.py").write_text(BASIT_NODE, encoding="utf-8")
            pk.yukle("basit")
            self.assertTrue((kurulu / "basit.py").is_file())

            pk.kaldir("basit")
            self.assertTrue((gelen / "basit.py").is_file())

    def test_external_zip_is_not_moved(self):
        """Gelen kutusu dışından verilen yol yerinde bırakılır."""
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu, _ = self.kur(tmp)
            disarida = Path(tmp) / "disari"
            disarida.mkdir()
            yol = disarida / "basit.zip"
            with zipfile.ZipFile(yol, "w") as zf:
                zf.writestr("basit.py", BASIT_NODE)

            pk.yukle(str(yol))
            self.assertTrue(yol.is_file(), "dışarıdaki dosya taşınmamalı")
            self.assertTrue((kurulu / "basit.py").is_file())


# --------------------------------------------------------------------- #
# Arayüzden gizleme
# --------------------------------------------------------------------- #
class TestMenudenGizleme(unittest.TestCase):
    def _arayuz(self, tmp, gizliler=()):
        from core.arayuz import Arayuz
        from core.config import Config
        from core.pipeline import Pipeline
        from core.session_memory import SessionMemory

        class M:
            def send(self, m, on_token=None, agirlik="hafif"):
                return "x"

        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        (nodes / "basit.py").write_text(BASIT_NODE, encoding="utf-8")
        defter = NodeDefteri()
        defter.klasoru_tara(nodes)

        cfg = Config()
        cfg.menu_gizli = list(gizliler)
        return Arayuz(
            pipeline=Pipeline(M(), SessionMemory()),
            node_defteri=defter,
            config=cfg,
            port=0,
        )

    def test_visible_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            adlar = [n["ad"] for m in arayuz.menuler() for n in m["nodelar"]]
            self.assertIn("basit", adlar)

    def test_hidden_node_leaves_the_menu(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp, gizliler=["basit"])
            self.assertEqual(arayuz.menuler(), [])

    def test_hidden_node_stays_registered(self):
        """Arayüzden gizlemek Node'u sistemden çıkarmaz: Dispatcher kullanır."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp, gizliler=["basit"])
            self.assertIsNotNone(arayuz.defter.bul("basit"))

    def test_hiding_is_a_user_setting_not_a_node_change(self):
        """Node dosyasına dokunulmaz; tercih ayarlar.yaml'da durur."""
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "ayarlar.yaml"
            ayarlar = Ayarlar(yol)
            ayarlar.menu_gizle("basit", True)
            self.assertIn("basit", ayarlar.oku().get("menu_gizli", []))

            ayarlar.menu_gizle("basit", False)
            self.assertNotIn("basit", ayarlar.oku().get("menu_gizli", []))


# --------------------------------------------------------------------- #
# Görsel desteği (OCR)
# --------------------------------------------------------------------- #
TEK_PIKSEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGA"
    "hKmMIQAAAABJRU5ErkJggg=="
)


class SahteGorselModel:
    def __init__(self):
        self.resimler = None

    def send(self, messages, on_token=None, agirlik="hafif"):
        return "düz metin cevabı"

    def gorsel_sor(self, prompt, resimler, agirlik="hafif"):
        self.resimler = resimler
        return "GÖRSELDEN OKUNAN YAZI"


class TestGorselDestegi(unittest.TestCase):
    def _calistir(self, dosya_yolu):
        defter = NodeDefteri()
        defter.klasoru_tara(KOK / "nodes")
        node = defter.bul("resim_metne")
        if node is None:
            self.skipTest("resim_metne kurulu değil")
        model = SahteGorselModel()
        y = NodeYurutucu(proje_kok=KOK, model_client=model, zaman_asimi=15)
        sonuc = y.calistir(
            node, defter.yol("resim_metne"), parametreler={"dosya_yolu": dosya_yolu}
        )
        return sonuc, model

    def test_image_goes_in_its_own_field_not_the_prompt(self):
        """
        Base64'ü prompt metnine gömmek sessizce başarısız olur: model
        görseli görmez, uydurmaya başlar.
        """
        with tempfile.TemporaryDirectory() as tmp:
            resim = Path(tmp) / "x.png"
            resim.write_bytes(TEK_PIKSEL)
            sonuc, model = self._calistir(str(resim))

            self.assertTrue(sonuc.gecti, sonuc.hata)
            self.assertEqual(sonuc.cikti, "GÖRSELDEN OKUNAN YAZI")
            self.assertTrue(model.resimler, "görsel ayrı alanda gönderilmedi")

    def test_wrong_format_is_refused_before_the_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            metin = Path(tmp) / "x.txt"
            metin.write_text("a", encoding="utf-8")
            sonuc, model = self._calistir(str(metin))

            self.assertFalse(sonuc.gecti)
            self.assertIn("Desteklenmeyen biçim", sonuc.hata)
            self.assertIsNone(model.resimler, "model boşuna çağrılmamalı")

    def test_missing_file_is_a_clear_error(self):
        sonuc, _ = self._calistir("/yok/boyle/resim.png")
        self.assertFalse(sonuc.gecti)
        self.assertIn("bulunamadı", sonuc.hata)


# --------------------------------------------------------------------- #
# Olay akışı (iç ses)
# --------------------------------------------------------------------- #
class TestOlayAkisi(unittest.TestCase):
    def _akis(self):
        from core.olay_akisi import OlayAkisi

        return OlayAkisi()

    def test_events_are_returned_in_order_without_gaps(self):
        akis = self._akis()
        for i in range(5):
            akis.ekle("adim", f"olay {i}")
        ilk = akis.sonrasi(0)
        self.assertEqual(len(ilk["olaylar"]), 5)
        self.assertEqual([o["sira"] for o in ilk["olaylar"]], [1, 2, 3, 4, 5])

    def test_asking_from_the_last_sequence_returns_nothing(self):
        """Sorgulama tekrar göstermemeli."""
        akis = self._akis()
        akis.ekle("adim", "bir")
        ilk = akis.sonrasi(0)
        self.assertEqual(akis.sonrasi(ilk["son_sira"])["olaylar"], [])

    def test_new_events_after_polling_are_delivered(self):
        akis = self._akis()
        akis.ekle("adim", "bir")
        sira = akis.sonrasi(0)["son_sira"]
        akis.ekle("adim", "iki")
        yeni = akis.sonrasi(sira)["olaylar"]
        self.assertEqual(len(yeni), 1)
        self.assertEqual(yeni[0]["metin"], "iki")

    def test_old_events_are_dropped(self):
        from core.olay_akisi import OlayAkisi

        akis = OlayAkisi(azami=3)
        for i in range(10):
            akis.ekle("adim", f"olay {i}")
        self.assertEqual(akis.sayi, 3)

    def test_long_text_is_trimmed(self):
        akis = self._akis()
        akis.ekle("bilgi", "A" * 5000)
        self.assertLess(len(akis.sonrasi(0)["olaylar"][0]["metin"]), 500)

    def test_empty_events_are_ignored(self):
        akis = self._akis()
        akis.ekle("bilgi", "")
        akis.ekle("bilgi", "   ")
        self.assertEqual(akis.sayi, 0)

    def test_journal_feeds_the_stream(self):
        """İki ayrı sinyal kaynağı olmamalı: akış günlüğe bağlıdır."""
        from core.gunluk import Gunluk

        with tempfile.TemporaryDirectory() as tmp:
            akis = self._akis()
            gunluk = Gunluk(Path(tmp), akis=akis)
            gunluk.adim("dosya_oku çalıştı", 0.3)
            gunluk.hata("bir şey patladı")
            olaylar = akis.sonrasi(0)["olaylar"]
            turler = [o["tur"] for o in olaylar]
            self.assertIn("adim", turler)
            self.assertIn("hata", turler)

    def test_broken_stream_does_not_break_the_journal(self):
        from core.gunluk import Gunluk

        class Patlayan:
            def ekle(self, *a, **k):
                raise RuntimeError("akış öldü")

        with tempfile.TemporaryDirectory() as tmp:
            gunluk = Gunluk(Path(tmp), akis=Patlayan())
            gunluk.adim("bir şey")   # patlamamalı
            self.assertIn("bir şey", gunluk.yol.read_text(encoding="utf-8"))


# --------------------------------------------------------------------- #
# Node ekranı
# --------------------------------------------------------------------- #
class TestNodeEkrani(unittest.TestCase):
    def _arayuz(self, tmp):
        from core.arayuz import Arayuz
        from core.ayarlar import Ayarlar
        from core.config import Config
        from core.pipeline import Pipeline
        from core.session_memory import SessionMemory

        class M:
            def send(self, m, on_token=None, agirlik="hafif"):
                return "x"

        kok = Path(tmp)
        gelen = kok / "nodes"
        kurulu = kok / "nodes_kurulu"
        gelen.mkdir()
        kurulu.mkdir()
        (kurulu / "basit.py").write_text(BASIT_NODE, encoding="utf-8")
        (gelen / "bekleyen.py").write_text(
            BASIT_NODE.replace('"basit"', '"bekleyen"').replace(
                "class Basit", "class Bekleyen"
            ),
            encoding="utf-8",
        )

        defter = NodeDefteri()
        defter.klasoru_tara(kurulu, oncelik=10)
        cfg = Config()
        cfg.ayarlar_path = kok / "ayarlar.yaml"
        pk = NodePaketleyici(gelen_kutusu=gelen, kurulu_dizin=kurulu)
        return Arayuz(
            pipeline=Pipeline(M(), SessionMemory()),
            node_defteri=defter,
            config=cfg,
            node_paketleyici=pk,
            port=0,
        )

    def test_screen_lists_installed_and_waiting(self):
        with tempfile.TemporaryDirectory() as tmp:
            veri = self._arayuz(tmp).node_ekrani()
            self.assertIn("basit", [n["ad"] for n in veri["kurulular"]])
            self.assertIn("bekleyen", [n["ad"] for n in veri["bekleyenler"]])

    def test_install_moves_from_waiting_to_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            self.assertEqual(arayuz.node_kur("bekleyen").get("tamam"), True)
            veri = arayuz.node_tara()
            self.assertEqual(veri["bekleyenler"], [])
            self.assertIn("bekleyen", [n["ad"] for n in veri["kurulular"]])

    def test_remove_puts_it_back_to_waiting(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            self.assertEqual(arayuz.node_kaldir("basit").get("tamam"), True)
            veri = arayuz.node_tara()
            self.assertIn("basit", [n["ad"] for n in veri["bekleyenler"]])

    def test_hiding_keeps_the_node_but_removes_the_button(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            self.assertEqual(
                arayuz.menu_gizle("basit", True).get("arayuzde"), False
            )
            self.assertEqual(arayuz.menuler(), [], "düğme kalkmalı")
            self.assertIsNotNone(arayuz.defter.bul("basit"), "Node sistemde kalmalı")

    def test_hiding_is_reversible(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            arayuz.menu_gizle("basit", True)
            arayuz.menu_gizle("basit", False)
            adlar = [n["ad"] for m in arayuz.menuler() for n in m["nodelar"]]
            self.assertIn("basit", adlar)

    def test_rescan_picks_up_files_added_while_open(self):
        """Ekran açıkken eklenen dosya görünmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            gelen = Path(tmp) / "nodes"
            (gelen / "sonradan.py").write_text(
                BASIT_NODE.replace('"basit"', '"sonradan"').replace(
                    "class Basit", "class Sonradan"
                ),
                encoding="utf-8",
            )
            veri = arayuz.node_tara()
            self.assertIn("sonradan", [n["ad"] for n in veri["bekleyenler"]])

    def test_unknown_node_removal_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("hata", self._arayuz(tmp).node_kaldir("yok_boyle"))


# --------------------------------------------------------------------- #
# Organ ve plugin keşfi
# --------------------------------------------------------------------- #
ORNEK_ORGAN = "\n".join(
    [
        "from core.girdi import GirdiOrgani",
        "",
        "",
        "class Denek(GirdiOrgani):",
        '    ad = "denek_organ"',
        "",
        "    def baslat(self, gonder):",
        "        pass",
        "",
        "    def durdur(self):",
        "        pass",
    ]
)

ORNEK_PLUGIN = "\n".join(
    [
        "from core.plugin import Plugin",
        "",
        "",
        "class Denek(Plugin):",
        '    ad = "denek_plugin"',
        '    baslik = "Denek Plugin"',
        '    aciklama = "deneme"',
        '    menu = ["Yazar", "Araçlar"]',
        "    arayuz = True",
        "    ust_menu = True",
        '    gerekli_nodelar = ["olmayan_node"]',
        "    parametreler = {}",
        "",
        "    def calistir(self, girdi, baglam) -> str:",
        '        return "ok"',
    ]
)


class TestParcaDefteri(unittest.TestCase):
    def _defter(self, tmp, organ=True, plugin=True, node_adlari=()):
        from core.parca_defteri import ParcaDefteri

        kok = Path(tmp)
        (kok / "organlar").mkdir()
        (kok / "pluginler").mkdir()
        if organ:
            (kok / "organlar" / "denek.py").write_text(ORNEK_ORGAN, encoding="utf-8")
        if plugin:
            (kok / "pluginler" / "denek.py").write_text(ORNEK_PLUGIN, encoding="utf-8")

        d = ParcaDefteri()
        d.organlari_tara(kok / "organlar")
        d.pluginleri_tara(kok / "pluginler", node_adlari=node_adlari)
        return d

    def test_organ_is_discovered_from_the_folder(self):
        """Model bir organ yazdığında elle kayıt gerekmemeli."""
        with tempfile.TemporaryDirectory() as tmp:
            d = self._defter(tmp)
            self.assertIn("denek_organ", d.organlar)
            self.assertIsNotNone(d.organ_bul("denek_organ"))

    def test_plugin_is_discovered_with_its_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            kayit = self._defter(tmp).plugin_bul("denek_plugin")
            self.assertIsNotNone(kayit)
            self.assertTrue(kayit.plugin.arayuz)
            self.assertTrue(kayit.plugin.ust_menu)
            self.assertEqual(kayit.plugin.menu, ["Yazar", "Araçlar"])

    def test_missing_dependency_does_not_block_registration(self):
        """Plugin görünür kalır ve NEYİN eksik olduğu söylenir."""
        with tempfile.TemporaryDirectory() as tmp:
            kayit = self._defter(tmp).plugin_bul("denek_plugin")
            self.assertFalse(kayit.calisabilir)
            self.assertEqual(kayit.eksik_nodelar, ["olmayan_node"])

    def test_dependency_satisfied_makes_it_runnable(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._defter(tmp, node_adlari=["olmayan_node"])
            self.assertTrue(d.plugin_bul("denek_plugin").calisabilir)

    def test_broken_file_is_rejected_not_fatal(self):
        from core.parca_defteri import ParcaDefteri

        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            (kok / "organlar").mkdir()
            (kok / "organlar" / "bozuk.py").write_text("class ((( ", encoding="utf-8")
            (kok / "organlar" / "iyi.py").write_text(ORNEK_ORGAN, encoding="utf-8")

            d = ParcaDefteri()
            d.organlari_tara(kok / "organlar")
            self.assertIn("denek_organ", d.organlar, "sağlam organ yüklenmeli")
            self.assertTrue(any("yüklenemedi" in r.sebep for r in d.redler))

    def test_nameless_part_is_refused(self):
        from core.parca_defteri import ParcaDefteri

        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            (kok / "organlar").mkdir()
            (kok / "organlar" / "adsiz.py").write_text(
                ORNEK_ORGAN.replace('ad = "denek_organ"', 'ad = ""'), encoding="utf-8"
            )
            d = ParcaDefteri()
            d.organlari_tara(kok / "organlar")
            self.assertEqual(d.organlar, {})
            self.assertTrue(d.redler)

    def test_missing_folder_is_not_an_error(self):
        from core.parca_defteri import ParcaDefteri

        d = ParcaDefteri()
        d.organlari_tara(Path("/yok/boyle"))
        d.pluginleri_tara(Path("/yok/boyle"))
        self.assertEqual(d.organlar, {})
        self.assertEqual(d.pluginler, {})


class TestPluginGorunurluk(unittest.TestCase):
    """Plugin iki yerde birden görünebilir; kullanıcı ayrı ayrı seçer."""

    def _arayuz(self, tmp):
        from core.arayuz import Arayuz
        from core.config import Config
        from core.parca_defteri import ParcaDefteri
        from core.pipeline import Pipeline
        from core.session_memory import SessionMemory

        class M:
            def send(self, m, on_token=None, agirlik="hafif"):
                return "x"

        kok = Path(tmp)
        (kok / "pluginler").mkdir()
        (kok / "pluginler" / "denek.py").write_text(ORNEK_PLUGIN, encoding="utf-8")
        d = ParcaDefteri()
        d.pluginleri_tara(kok / "pluginler", node_adlari=["olmayan_node"])

        cfg = Config()
        cfg.ayarlar_path = kok / "ayarlar.yaml"
        return Arayuz(
            pipeline=Pipeline(M(), SessionMemory()),
            node_defteri=NodeDefteri(),
            config=cfg,
            parca_defteri=d,
            port=0,
        )

    def test_defaults_come_from_the_plugin(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self._arayuz(tmp)._plugin_listesi()[0]
            self.assertTrue(p["arayuz"])
            self.assertTrue(p["ust_menu"])

    def test_user_choice_overrides_the_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            arayuz.plugin_gorunurluk("denek_plugin", arayuz=True, ust_menu=False)
            p = arayuz._plugin_listesi()[0]
            self.assertTrue(p["arayuz"])
            self.assertFalse(p["ust_menu"])

    def test_top_menu_reflects_the_choice(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            self.assertEqual(len(arayuz.ust_menu()), 1)
            arayuz.plugin_gorunurluk("denek_plugin", arayuz=True, ust_menu=False)
            self.assertEqual(arayuz.ust_menu(), [])

    def test_both_places_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            arayuz.plugin_gorunurluk("denek_plugin", arayuz=True, ust_menu=True)
            p = arayuz._plugin_listesi()[0]
            self.assertTrue(p["arayuz"] and p["ust_menu"])

    def test_preference_is_stored_not_written_into_the_plugin(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz = self._arayuz(tmp)
            once = (Path(tmp) / "pluginler" / "denek.py").read_text(encoding="utf-8")
            arayuz.plugin_gorunurluk("denek_plugin", arayuz=False, ust_menu=False)
            sonra = (Path(tmp) / "pluginler" / "denek.py").read_text(encoding="utf-8")
            self.assertEqual(once, sonra, "plugin dosyasına dokunulmamalı")
            self.assertTrue((Path(tmp) / "ayarlar.yaml").is_file())


if __name__ == "__main__":
    unittest.main()
