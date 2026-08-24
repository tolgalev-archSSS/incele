"""
Dispatcher + Plugin entegrasyonu (Bölüm 58).

test_dispatcher.py'deki desenin aynısı: Karar Modu sahte, ne
döndüreceği testte belirleniyor. Ama Plugin'in `node_calistir` ile
çağırdığı Node'lar SAHTE DEĞİL — gerçek Node.calistir() çalışıyor,
böylece köprünün gerçekten çalıştığı doğrulanıyor (yalnızca planın
doğru ayrıştırıldığı değil).
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dispatcher import Dispatcher  # noqa: E402
from core.node import Node, NodeHatasi  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.parca_defteri import ParcaDefteri, PluginKaydi  # noqa: E402
from core.plugin import Plugin  # noqa: E402
from core.slot import SlotContext  # noqa: E402

FIILLER = ["yap", "oluştur", "özetle", "oku", "ara", "hesapla", "birleştir"]


class SahteIstemci:
    """decide() Karar Modu için; send() Plugin'in modele_sor'u için."""

    def __init__(self, kararlar=None, cevap="model cevabı"):
        self.kararlar = list(kararlar or [])
        self.cevap = cevap

    def decide(self, prompt, agirlik="hafif"):
        if not self.kararlar:
            return '{"adimlar": []}'
        return self.kararlar.pop(0)

    def send(self, messages, on_token=None, agirlik="hafif"):
        return self.cevap


def node_yap(ad, calistir, tetik=None, parametreler=None):
    return type(
        "N",
        (Node,),
        dict(
            ad=ad,
            tetik_ifadesi=tetik or f"{ad} gerektiğinde.",
            agirlik="hafif",
            gerekce="test amaçlı, tek adım",
            parametreler=parametreler or {},
            calistir=calistir,
        ),
    )()


def plugin_yap(ad, calistir, tetik=None, gerekli_nodelar=None, parametreler=None):
    sinif = type(
        "P",
        (Plugin,),
        dict(
            ad=ad,
            baslik=ad,
            aciklama=f"{ad} test plugin'i.",
            tetik_ifadesi=tetik or f"{ad} gerektiğinde.",
            gerekli_nodelar=list(gerekli_nodelar or []),
            parametreler=parametreler or {},
            calistir=calistir,
        ),
    )
    return sinif()


def defterler(nodelar=(), pluginler=()):
    """Node'ları ve Plugin'leri gerçek defterlere kaydeder (sahte değil)."""
    ndefter = NodeDefteri()
    for n in nodelar:
        ndefter.kaydet(n)

    pdefter = ParcaDefteri()
    node_adlari = {n.ad for n in nodelar}
    for p in pluginler:
        eksik = [g for g in p.gerekli_nodelar if g not in node_adlari]
        pdefter.pluginler[p.ad] = PluginKaydi(
            ad=p.ad, plugin=p, yol="test", eksik_nodelar=eksik
        )
    return ndefter, pdefter


def kur(nodelar=(), pluginler=(), istemci=None, azami_adim=5):
    ndefter, pdefter = defterler(nodelar, pluginler)
    istemci = istemci or SahteIstemci()
    disp = Dispatcher(
        model_client=istemci,
        node_defteri=ndefter,
        parca_defteri=pdefter,
        azami_adim=azami_adim,
        eylem_fiilleri=FIILLER,
        bildir=lambda m: None,
    )
    return disp, istemci, ndefter, pdefter


def calistir(disp, metin):
    return disp.before_model(SlotContext(user_input=metin, messages=[]))


class PluginDispatchTest(unittest.TestCase):
    def test_plugin_aday_olur_ve_secilir(self):
        """Karar Modu bir Plugin'i seçince, Plugin gerçekten çalışır."""
        calisti = {"oldu": False}

        def gövde(self, girdi, baglam):
            calisti["oldu"] = True
            return f"plugin çalıştı: {girdi.parametre('konu')}"

        p = plugin_yap(
            "haber_topla",
            gövde,
            tetik="Kullanıcı haber toplamak istediğinde.",
            parametreler={"konu": "hangi konuda"},
        )
        karar = json.dumps(
            {"adimlar": [{"node": "haber_topla", "parametreler": {"konu": "spor"}}]}
        )
        disp, _, _, _ = kur(pluginler=[p], istemci=SahteIstemci(kararlar=[karar]))

        sonuc = calistir(disp, "spor hakkında haber topla")

        self.assertTrue(calisti["oldu"])
        self.assertEqual(sonuc, "plugin çalıştı: spor")

    def test_plugin_node_calistir_koprusu_gercekten_calisir(self):
        """
        Plugin'in çağırdığı Node GERÇEKTEN çalışır (stub değil) — köprü
        (`baglam.node_calistir`) doğru kablolu.
        """
        def kelime_say_gövde(self, girdi, baglam):
            metin = girdi.parametreler.get("metin", "")
            return str(len(metin.split()))

        def plugin_gövde(self, girdi, baglam):
            sayi = baglam.node_calistir(
                "kelime_say", {"metin": girdi.parametre("metin")}
            )
            return f"kelime sayısı: {sayi}"

        n = node_yap("kelime_say", kelime_say_gövde,
                      parametreler={"metin": "sayılacak metin"})
        p = plugin_yap(
            "metin_analiz", plugin_gövde,
            tetik="Kullanıcı metin analizi istediğinde.",
            gerekli_nodelar=["kelime_say"],
            parametreler={"metin": "analiz edilecek metin"},
        )
        karar = json.dumps(
            {"adimlar": [{"node": "metin_analiz",
                          "parametreler": {"metin": "bir iki üç dört"}}]}
        )
        disp, _, _, _ = kur(
            nodelar=[n], pluginler=[p], istemci=SahteIstemci(kararlar=[karar])
        )

        sonuc = calistir(disp, "bu metni analiz et")

        self.assertEqual(sonuc, "kelime sayısı: 4")

    def test_eksik_bagimliligi_olan_plugin_aday_olmaz(self):
        """`gerekli_nodelar`daki Node kurulu değilse Plugin adaylığa girmez."""
        p = plugin_yap(
            "eksik_plugin", lambda self, g, b: "hiç çalışmamalı",
            tetik="Kullanıcı bir şey istediğinde.",
            gerekli_nodelar=["olmayan_node"],
        )
        disp, _, _, pdefter = kur(pluginler=[p])

        self.assertEqual(disp._calisabilir_pluginler(), [])
        self.assertNotIn(p, disp._adaylar("bir şey istiyorum"))

    def test_plugin_node_calistir_olmayan_nodu_isterse_hata_verir(self):
        """Plugin var olmayan bir Node isterse NodeHatasi olarak geri döner, gövde düşmez."""
        def plugin_gövde(self, girdi, baglam):
            return baglam.node_calistir("yok_boyle_node", {})

        p = plugin_yap(
            "bozuk_plugin", plugin_gövde, tetik="Kullanıcı bir şey istediğinde."
        )
        karar = json.dumps({"adimlar": [{"node": "bozuk_plugin", "parametreler": {}}]})
        disp, _, _, _ = kur(pluginler=[p], istemci=SahteIstemci(kararlar=[karar]))

        sonuc = calistir(disp, "bir şey yap")

        self.assertIn("bozuk_plugin", sonuc)
        self.assertIn("hata", sonuc.lower())

    def test_parca_defteri_verilmezse_eski_davranis_korunur(self):
        """`parca_defteri=None` (varsayılan) iken Dispatcher yalnızca Node'larla çalışır."""
        n = node_yap("selam_ver", lambda self, g, b: "merhaba")
        ndefter = NodeDefteri()
        ndefter.kaydet(n)
        disp = Dispatcher(
            model_client=SahteIstemci(
                kararlar=[json.dumps({"adimlar": [{"node": "selam_ver", "parametreler": {}}]})]
            ),
            node_defteri=ndefter,
            eylem_fiilleri=FIILLER,
            bildir=lambda m: None,
        )
        self.assertIsNone(disp.parca_defteri)
        self.assertEqual(calistir(disp, "selam ver"), "merhaba")


if __name__ == "__main__":
    unittest.main()
