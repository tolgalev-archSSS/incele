"""
`nodes/internet_arastir.py` testleri — önceden bu Node'un hiç testi
yoktu (Bölüm 56'da yazıldı, yalnızca elle sınandı). Bölüm 79'un
düzeltmesiyle birlikte kalıcı testler ekleniyor.

Gerçek ağ isteği atılmıyor — `WebKaynagi.ara` ve `baglam.modele_sor`
sahte. Asıl doğrulanan şey: (a) belirsizlik talimatının prompt'a
gerçekten girmesi, (b) `derin` parametresinin sonuç sayısını ve
prompt'u gerçekten değiştirmesi — modelin bu talimata gerçekte nasıl
uyacağı ayrı bir soru, bu testler onu değil mekanizmayı doğruluyor.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.arastirma import Aday  # noqa: E402
from core.node import NodeGirdi, NodeHatasi  # noqa: E402
from nodes.internet_arastir import (  # noqa: E402
    AZAMI_SONUC,
    AZAMI_SONUC_DERIN,
    InternetArastir,
)


class SahteBaglam:
    def __init__(self, cevap="sahte cevap"):
        self.cevap = cevap
        self.gonderilen_promptlar = []

    def modele_sor(self, prompt, resimler=None):
        self.gonderilen_promptlar.append(prompt)
        return self.cevap


def sahte_adaylar(n=3):
    return [
        Aday(ad=f"Sonuç {i}", link=f"https://ornek.com/{i}", aciklama=f"açıklama {i}")
        for i in range(n)
    ]


class InternetArastirTest(unittest.TestCase):
    def test_bos_sorgu_hata_verir(self):
        node = InternetArastir()
        girdi = NodeGirdi(metin="", parametreler={"sorgu": ""})
        with self.assertRaises(NodeHatasi):
            node.calistir(girdi, SahteBaglam())

    def test_sonuc_yoksa_model_hic_cagrilmaz(self):
        baglam = SahteBaglam()
        with patch("nodes.internet_arastir.WebKaynagi.ara", return_value=[]):
            node = InternetArastir()
            girdi = NodeGirdi(metin="", parametreler={"sorgu": "olmayan bir şey"})
            sonuc = node.calistir(girdi, baglam)

        self.assertIn("sonuç bulunamadı", sonuc)
        self.assertEqual(baglam.gonderilen_promptlar, [])

    def test_arama_patlarsa_NodeHatasi(self):
        with patch(
            "nodes.internet_arastir.WebKaynagi.ara",
            side_effect=TimeoutError("bağlantı zaman aşımı"),
        ):
            node = InternetArastir()
            girdi = NodeGirdi(metin="", parametreler={"sorgu": "test"})
            with self.assertRaises(NodeHatasi):
                node.calistir(girdi, SahteBaglam())

    def test_varsayilan_azami_sonuc_kullanilir(self):
        """`derin` belirtilmediyse normal sonuç sayısı (5) istenmeli."""
        cagrilan = {}

        def sahte_ara(self, sorgu, adet):
            cagrilan["adet"] = adet
            return sahte_adaylar(2)

        with patch("nodes.internet_arastir.WebKaynagi.ara", sahte_ara):
            node = InternetArastir()
            girdi = NodeGirdi(metin="", parametreler={"sorgu": "test"})
            node.calistir(girdi, SahteBaglam())

        self.assertEqual(cagrilan["adet"], AZAMI_SONUC)

    def test_derin_evet_ise_daha_fazla_sonuc_istenir(self):
        """Bölüm 79 — kullanıcı 'derin araştır' dediğinde Dispatcher
        `derin='evet'` set edebilir, bu daha geniş bir arama yapmalı."""
        cagrilan = {}

        def sahte_ara(self, sorgu, adet):
            cagrilan["adet"] = adet
            return sahte_adaylar(2)

        with patch("nodes.internet_arastir.WebKaynagi.ara", sahte_ara):
            node = InternetArastir()
            girdi = NodeGirdi(
                metin="", parametreler={"sorgu": "test", "derin": "evet"}
            )
            node.calistir(girdi, SahteBaglam())

        self.assertEqual(cagrilan["adet"], AZAMI_SONUC_DERIN)
        self.assertGreater(AZAMI_SONUC_DERIN, AZAMI_SONUC)

    def test_prompt_belirsizlik_talimatini_iceriyor(self):
        """Bölüm 79'un asıl düzeltmesi: modele 'birden fazla farklı
        kişi/varlık varsa hepsini ayır, birleştirme' denmeli — gerçek
        kullanımda 6 farklı 'Tolga Tandoğan'ın tek kişi gibi
        sunulduğu bulunmuştu."""
        baglam = SahteBaglam()
        with patch(
            "nodes.internet_arastir.WebKaynagi.ara", return_value=sahte_adaylar(3)
        ):
            node = InternetArastir()
            girdi = NodeGirdi(metin="", parametreler={"sorgu": "Tolga Tandoğan"})
            node.calistir(girdi, baglam)

        prompt = baglam.gonderilen_promptlar[0]
        self.assertIn("FARKLI", prompt)
        self.assertIn("birleştirme", prompt)

    def test_derin_modda_prompt_ayrintili_yazmayi_ister(self):
        baglam = SahteBaglam()
        with patch(
            "nodes.internet_arastir.WebKaynagi.ara", return_value=sahte_adaylar(3)
        ):
            node = InternetArastir()
            girdi = NodeGirdi(
                metin="", parametreler={"sorgu": "test", "derin": "evet"}
            )
            node.calistir(girdi, baglam)

        self.assertIn("derinlemesine", baglam.gonderilen_promptlar[0])

    def test_kaynaklar_ciktiya_eklenir(self):
        with patch(
            "nodes.internet_arastir.WebKaynagi.ara", return_value=sahte_adaylar(2)
        ):
            node = InternetArastir()
            girdi = NodeGirdi(metin="", parametreler={"sorgu": "test"})
            sonuc = node.calistir(girdi, SahteBaglam(cevap="özet cevap"))

        self.assertTrue(sonuc.startswith("özet cevap"))
        self.assertIn("🔗 Kaynaklar:", sonuc)
        self.assertIn("https://ornek.com/0", sonuc)

    def test_girdi_metninden_sorgu_alinabilir(self):
        """`sorgu` parametresi boşsa `girdi.metin`e düşülmeli (Dispatcher
        parametreyi doldurmazsa bile çalışsın diye)."""
        cagrilan = {}

        def sahte_ara(self, sorgu, adet):
            cagrilan["sorgu"] = sorgu
            return sahte_adaylar(1)

        with patch("nodes.internet_arastir.WebKaynagi.ara", sahte_ara):
            node = InternetArastir()
            girdi = NodeGirdi(metin="bunu araştır", parametreler={})
            node.calistir(girdi, SahteBaglam())

        self.assertEqual(cagrilan["sorgu"], "bunu araştır")


if __name__ == "__main__":
    unittest.main()
