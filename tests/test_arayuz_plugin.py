"""
Arayüzden Plugin çalıştırma — menü yolu (Bölüm 58).

Dispatcher'a hiç uğramaz: "düğmeye basmak = tetikleyici." Sunucu
gerçekten ayağa kaldırılır, HTTP üzerinden konuşulur — Node testlerinin
(`test_arayuz.py`) aynı deseni.
"""

import json
import sys
import tempfile
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.arayuz import Arayuz  # noqa: E402
from core.node import Node  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.parca_defteri import ParcaDefteri, PluginKaydi  # noqa: E402
from core.pipeline import Pipeline  # noqa: E402
from core.plugin import Plugin  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402


class SahteModel:
    def __init__(self):
        self.gorsel_cagrisi = None

    def send(self, messages, on_token=None, agirlik="hafif"):
        return "model cevabı"

    def gorsel_sor(self, prompt, resimler, agirlik="hafif"):
        self.gorsel_cagrisi = (prompt, resimler, agirlik)
        return "görsel cevabı"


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


def plugin_yap(ad, **alanlar):
    temel = dict(
        ad=ad,
        baslik=ad,
        aciklama=f"{ad} plugin açıklaması",
        tetik_ifadesi=f"{ad} gerektiğinde.",
        gerekli_nodelar=[],
        parametreler={},
        calistir=lambda self, g, b: f"{ad} çalıştı",
    )
    temel.update(alanlar)
    return type("P", (Plugin,), temel)()


class TestPluginArayuz(unittest.TestCase):
    def setUp(self):
        ndefter = NodeDefteri()
        ndefter.kaydet(
            node_yap(
                "kelime_say",
                parametreler={"metin": "sayılacak metin"},
                calistir=lambda self, g, b: str(len(g.parametre("metin").split())),
            )
        )

        pdefter = ParcaDefteri()
        # Bağımlılığı karşılanan, çalışan bir plugin.
        koprulu = plugin_yap(
            "metin_analiz",
            gerekli_nodelar=["kelime_say"],
            parametreler={"metin": "analiz edilecek metin"},
            calistir=lambda self, g, b: (
                f"kelime: {b.node_calistir('kelime_say', {'metin': g.parametre('metin')})}"
            ),
        )
        pdefter.pluginler["metin_analiz"] = PluginKaydi(
            ad="metin_analiz", plugin=koprulu, yol="test", eksik_nodelar=[]
        )
        # Bağımlılığı eksik, çalışamayan bir plugin.
        eksik = plugin_yap("eksik_plugin", gerekli_nodelar=["olmayan_node"])
        pdefter.pluginler["eksik_plugin"] = PluginKaydi(
            ad="eksik_plugin", plugin=eksik, yol="test",
            eksik_nodelar=["olmayan_node"],
        )

        self.sahte_model = SahteModel()
        self.pipe = Pipeline(self.sahte_model, SessionMemory())
        self.arayuz = Arayuz(
            pipeline=self.pipe, node_defteri=ndefter, parca_defteri=pdefter,
            port=8898,
        )
        self.arayuz.baslat()

    def tearDown(self):
        self.arayuz.durdur()

    def _cagir(self, yol, govde=None):
        url = f"http://127.0.0.1:{self.arayuz.port}{yol}?jeton={self.arayuz.jeton}"
        veri = json.dumps(govde).encode() if govde is not None else None
        istek = urllib.request.Request(
            url, data=veri, headers={"Content-Type": "application/json"}
        )
        return json.loads(urllib.request.urlopen(istek, timeout=5).read())

    def _cagir_ham(self, yol):
        """JSON değil, ham gövde + içerik türü + durum kodu döner —
        popup'ın gerçekten HTML aldığını doğrulamak için."""
        import urllib.error

        url = f"http://127.0.0.1:{self.arayuz.port}{yol}&jeton={self.arayuz.jeton}"
        try:
            c = urllib.request.urlopen(url, timeout=5)
            return c.status, c.headers.get("Content-Type", ""), c.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read().decode()

    def test_dogrudan_metot_koprulu_node_u_gercekten_calistirir(self):
        """`node_calistir` köprüsü gerçek Node'u çalıştırır — sahte değil."""
        sonuc = self.arayuz.plugin_calistir(
            "metin_analiz", {"metin": "bir iki üç dört beş"}
        )
        self.assertEqual(sonuc, {"cikti": "kelime: 5"})

    def test_dogrudan_metot_olmayan_plugin(self):
        self.assertIn("hata", self.arayuz.plugin_calistir("yok_boyle", {}))

    def test_dogrudan_metot_eksik_bagimlilik(self):
        sonuc = self.arayuz.plugin_calistir("eksik_plugin", {})
        self.assertIn("hata", sonuc)
        self.assertIn("olmayan_node", sonuc["hata"])

    def test_http_uzerinden_plugin_calistirma(self):
        c = self._cagir(
            "/api/plugin", {"ad": "metin_analiz", "parametreler": {"metin": "tek iki"}}
        )
        self.assertEqual(c["cikti"], "kelime: 2")

    def test_plugin_listesinde_parametreler_gorunur(self):
        """
        `/api/nodeler` yerine doğrudan metot: o uç nokta gerçek diski
        yeniden tarıyor (`node_tara`), bu test yalnızca listeleme
        alanını doğrulamak istiyor, gövdenin gerçek Node'larını değil.
        """
        listeleme = self.arayuz._plugin_listesi()
        plugin = next(p for p in listeleme if p["ad"] == "metin_analiz")
        self.assertIn("metin", [p["ad"] for p in plugin["parametreler"]])

    def test_plugin_listesinde_tur_ve_etiket_var(self):
        """
        Bölüm 77 — üst menü `aracSec`/`aracCalistir`'i kullanmaya
        başladı, bunlar `node.tur` ve `node.etiket`'e bakıyor.
        `_plugin_listesi()` bu iki alanı taşımazsa üst menüden
        çalıştırma yanlışlıkla `/api/node`'a giderdi (Bölüm 66'daki
        hatanın üst menüdeki karşılığı).
        """
        listeleme = self.arayuz._plugin_listesi()
        plugin = next(p for p in listeleme if p["ad"] == "metin_analiz")
        self.assertEqual(plugin["tur"], "plugin")
        self.assertEqual(plugin["etiket"], plugin["baslik"])


    def test_plugin_baglam_gorsel_destekliyor(self):
        """
        `PluginBaglam.modele_sor(prompt, resimler=...)` Dispatcher
        yolundaki (`dispatcher.py:_plugin_baglam`) davranışla tutarlı
        olmalı — aksi halde menüden çalışan bir plugin, resimler
        vermeye çalıştığında TypeError ile çöker.
        """
        gorsel_gonderen = plugin_yap(
            "gorsel_gonderen",
            calistir=lambda self, g, b: b.modele_sor(
                "bu resimde ne var", resimler=["b64veri"]
            ),
        )
        self.pdefter = self.arayuz.parca_defteri
        self.pdefter.pluginler["gorsel_gonderen"] = PluginKaydi(
            ad="gorsel_gonderen", plugin=gorsel_gonderen, yol="test",
            eksik_nodelar=[],
        )

        sonuc = self.arayuz.plugin_calistir("gorsel_gonderen", {})

        self.assertEqual(sonuc, {"cikti": "görsel cevabı"})
        self.assertIsNotNone(self.sahte_model.gorsel_cagrisi)
        prompt, resimler, _ = self.sahte_model.gorsel_cagrisi
        self.assertEqual(resimler, ["b64veri"])

    def test_node_baglam_gorsel_destekliyor(self):
        """Aynı doğrulama Node'un menüden elle çalıştırma yolu için."""
        n = node_yap(
            "gorsel_node",
            calistir=lambda self, g, b: b.modele_sor(
                "bu resimde ne var", resimler=["b64veri"]
            ),
        )
        self.arayuz.defter.kaydet(n)

        sonuc = self.arayuz.node_calistir("gorsel_node", {})

        self.assertEqual(sonuc, {"cikti": "görsel cevabı"})
        self.assertIsNotNone(self.sahte_model.gorsel_cagrisi)

    def test_plugin_arayuzu_html_iceriğini_doner(self):
        with tempfile.TemporaryDirectory() as tmp:
            klasor = Path(tmp)
            py_yolu = klasor / "ozel.py"
            py_yolu.write_text("# plugin")
            (klasor / "ozel.html").write_text("<h1>merhaba</h1>")

            p = plugin_yap("ozel", arayuz_dosyasi="ozel.html")
            self.arayuz.parca_defteri.pluginler["ozel"] = PluginKaydi(
                ad="ozel", plugin=p, yol=str(py_yolu), eksik_nodelar=[],
            )

            sonuc = self.arayuz.plugin_arayuzu("ozel")

        self.assertEqual(sonuc, {"html": "<h1>merhaba</h1>"})

    def test_plugin_arayuzu_yoksa_net_hata(self):
        # metin_analiz'in arayuz_dosyasi yok (setUp'ta boş bırakıldı)
        sonuc = self.arayuz.plugin_arayuzu("metin_analiz")
        self.assertIn("hata", sonuc)

    def test_plugin_arayuzu_olmayan_plugin(self):
        sonuc = self.arayuz.plugin_arayuzu("yok_boyle")
        self.assertIn("hata", sonuc)

    def test_plugin_arayuzu_yol_kacisi_reddedilir(self):
        """`arayuz_dosyasi`'na `../` sokup klasör dışına çıkmaya
        çalışmak reddedilmeli — güvenlik sınırı."""
        with tempfile.TemporaryDirectory() as tmp:
            klasor = Path(tmp)
            py_yolu = klasor / "ozel.py"
            py_yolu.write_text("# plugin")

            p = plugin_yap("ozel", arayuz_dosyasi="../../../etc/passwd")
            self.arayuz.parca_defteri.pluginler["ozel"] = PluginKaydi(
                ad="ozel", plugin=p, yol=str(py_yolu), eksik_nodelar=[],
            )

            sonuc = self.arayuz.plugin_arayuzu("ozel")

        self.assertIn("hata", sonuc)
        self.assertIn("geçersiz", sonuc["hata"])

    def test_plugin_arayuzu_dosya_bulunamazsa_net_hata(self):
        with tempfile.TemporaryDirectory() as tmp:
            klasor = Path(tmp)
            py_yolu = klasor / "ozel.py"
            py_yolu.write_text("# plugin")
            # ozel.html hiç yazılmadı

            p = plugin_yap("ozel", arayuz_dosyasi="ozel.html")
            self.arayuz.parca_defteri.pluginler["ozel"] = PluginKaydi(
                ad="ozel", plugin=p, yol=str(py_yolu), eksik_nodelar=[],
            )

            sonuc = self.arayuz.plugin_arayuzu("ozel")

        self.assertIn("hata", sonuc)

    def test_http_arayuz_ham_html_olarak_gelir(self):
        """`window.open(...)` bu URL'e doğrudan gidiyor — JSON değil,
        gerçek `text/html` content-type ile ham HTML dönmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            klasor = Path(tmp)
            py_yolu = klasor / "ozel.py"
            py_yolu.write_text("# plugin")
            (klasor / "ozel.html").write_text("<h1>merhaba popup</h1>")

            p = plugin_yap("ozel", arayuz_dosyasi="ozel.html")
            self.arayuz.parca_defteri.pluginler["ozel"] = PluginKaydi(
                ad="ozel", plugin=p, yol=str(py_yolu), eksik_nodelar=[],
            )

            durum, tur, govde = self._cagir_ham("/api/plugin/arayuz?ad=ozel")

        self.assertEqual(durum, 200)
        self.assertIn("text/html", tur)
        self.assertEqual(govde, "<h1>merhaba popup</h1>")

    def test_http_arayuz_hata_de_html_olarak_gelir_json_degil(self):
        """Popup'ta ham JSON görünmesin — hata da okunabilir bir HTML
        sayfası olarak gelmeli."""
        durum, tur, govde = self._cagir_ham("/api/plugin/arayuz?ad=yok_boyle")

        self.assertEqual(durum, 404)
        self.assertIn("text/html", tur)
        self.assertIn("diye bir plugin yok", govde)

    def test_http_arayuz_hata_mesaji_kacislanir(self):
        """Plugin adı (kullanıcıdan gelen) HTML'e kaçışlanmadan
        gömülürse XSS riski olurdu."""
        durum, tur, govde = self._cagir_ham(
            "/api/plugin/arayuz?ad=" + urllib.parse.quote("<script>x</script>")
        )
        self.assertNotIn("<script>x</script>", govde)


if __name__ == "__main__":
    unittest.main()
