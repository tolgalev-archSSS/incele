"""
Üretim hattı testleri — denetim bulgularının (S-01..S-09) karşılıkları.

Model çağrılmaz. Node denemesi GERÇEKTEN ayrı süreçte çalışır; bu
testler biraz yavaştır ve öyle olmalıdır, çünkü test edilen şey tam da
o ayrı sürecin davranışıdır.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import yetenek  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_deneme import NodeDenemesi  # noqa: E402
from core.node_uretim import (  # noqa: E402
    BITTI,
    IPTAL,
    ONAY,
    SORULAR,
    VAR,
    YETERSIZ,
    YOK,
    UretimHatti,
)
from core.node_yazar import NodeYazar  # noqa: E402

KOK = Path(__file__).resolve().parent.parent

MEVCUT_NODE = '''from core.node import Node

class MetinOzetle(Node):
    ad = "metin_ozetle"
    tetik_ifadesi = "Bir metni özetlemek gerektiğinde."
    aciklama = "Özetler."
    agirlik = "hafif"
    gerekce = "tek model çağrısı, dosya yok"
    parametreler = {"metin": "özetlenecek metin"}

    def calistir(self, girdi, baglam) -> str:
        return baglam.modele_sor(girdi.parametre("metin"))
'''


def tasarim(**degisiklik):
    t = {
        "ad": "resim_metne",
        "tetik_ifadesi": "Resimleri metne çevirmek gerektiğinde.",
        "aciklama": "Resimleri metne çevirir.",
        "agirlik": "hafif",
        "gerekce": "tek klasör okuma, model çağrısı yok",
        "tur": "plugin",
        "menu": "",
        "parametreler": {"klasor": "resim klasörü"},
        "ek_importlar": [],
        "calistir_kodu": (
            "    def calistir(self, girdi, baglam) -> str:\n"
            '        return "metin: " + girdi.parametre("klasor")\n'
        ),
    }
    t.update(degisiklik)
    return t


class SahteModel:
    def __init__(self, cozumleme=None, tasarimlar=None):
        self.cozumleme = cozumleme
        self.tasarimlar = list(tasarimlar or [])
        self.karar_sayisi = 0
        self.yazim_sayisi = 0
        self.yonergeler = []

    def decide(self, prompt, agirlik="hafif"):
        self.karar_sayisi += 1
        return json.dumps(self.cozumleme or {"isler": []}, ensure_ascii=False)

    def send(self, messages, on_token=None, agirlik="hafif"):
        self.yazim_sayisi += 1
        icerik = messages[0]["content"]
        if "EK YÖNERGE" in icerik:
            self.yonergeler.append(icerik.split("EK YÖNERGE")[1])
        t = self.tasarimlar.pop(0) if self.tasarimlar else tasarim()
        return json.dumps(t, ensure_ascii=False)


def hat_kur(tmp, cozumleme=None, tasarimlar=None, mevcut=True, hafiza=None):
    nodes = Path(tmp) / "nodes"
    nodes.mkdir()
    if mevcut:
        (nodes / "metin_ozetle.py").write_text(MEVCUT_NODE, encoding="utf-8")
    defter = NodeDefteri()
    defter.klasoru_tara(nodes)
    model = SahteModel(cozumleme, tasarimlar)
    yazar = NodeYazar(nodes_kok=nodes, model_client=model, dogrudan=True)
    hat = UretimHatti(
        node_yazar=yazar,
        node_defteri=defter,
        deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=8),
        model_client=model,
        hafiza=hafiza,
    )
    return hat, model, nodes


IKI_IS = {
    "isler": [
        {"ad": "resim_metne", "aciklama": "Resimleri metne çevirir", "durum": "yok"},
        {
            "ad": "ozet",
            "aciklama": "Metni özetler",
            "durum": "var",
            "mevcut": "metin_ozetle",
        },
    ]
}


# --------------------------------------------------------------------- #
# S-01 · Bağımlılık kontrolü
# --------------------------------------------------------------------- #
class TestYetenek(unittest.TestCase):
    def test_stdlib_is_found(self):
        rapor = yetenek.kontrol(["re", "json"])
        self.assertEqual(sorted(rapor.var), ["json", "re"])
        self.assertTrue(rapor.eksiksiz)

    def test_missing_module_is_reported(self):
        rapor = yetenek.kontrol(["yokboyle_modul_xyz"])
        self.assertEqual(rapor.yok, ["yokboyle_modul_xyz"])
        self.assertFalse(rapor.eksiksiz)
        self.assertIn("pip install", rapor.kurulum_onerisi())

    def test_contract_modules_are_skipped(self):
        self.assertTrue(yetenek.kontrol(["core.node"]).eksiksiz)

    def test_missing_dependency_stops_before_writing(self):
        """Eksik bağımlılık yazımdan ÖNCE yakalanmalı."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, model, nodes = hat_kur(
                tmp,
                cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]},
                tasarimlar=[tasarim(ek_importlar=["yokboyle_modul_xyz"])] * 3,
            )
            hat.basla("bir şey")
            hat.cevapla({"tekrar": "evet"})
            sonuc = hat.onayla().sonuclar[0]
            self.assertFalse(sonuc.basarili)
            self.assertIn("kurulu değil", sonuc.mesaj)
            self.assertEqual(list(nodes.glob("resim_metne*.py")), [])

    def test_pipeline_recovers_when_second_design_drops_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, model, _ = hat_kur(
                tmp,
                cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]},
                tasarimlar=[
                    tasarim(ek_importlar=["yokboyle_modul_xyz"]),
                    tasarim(ek_importlar=[]),
                ],
            )
            hat.basla("bir şey")
            hat.cevapla({"tekrar": "evet"})
            sonuc = hat.onayla().sonuclar[0]
            self.assertTrue(sonuc.basarili, sonuc.sorunlar)
            self.assertEqual(sonuc.deneme_sayisi, 2)
            self.assertTrue(any("KURULU DEĞİL" in y for y in model.yonergeler))


# --------------------------------------------------------------------- #
# Ayrı süreçte deneme
# --------------------------------------------------------------------- #
class TestDeneme(unittest.TestCase):
    def _dene(self, kod, ornek=None, zaman_asimi=8):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "denek.py"
            yol.write_text(kod, encoding="utf-8")
            return NodeDenemesi(proje_kok=KOK, zaman_asimi=zaman_asimi).dene(
                yol, ornek
            )

    def _node(self, govde, parametreler='{"a": "girdi"}'):
        return (
            "from core.node import Node, NodeHatasi\n"
            "class D(Node):\n"
            '    ad = "denek"\n'
            '    tetik_ifadesi = "Deneme gerektiğinde."\n'
            '    aciklama = "x"\n'
            '    agirlik = "hafif"\n'
            '    gerekce = "tek adım, tek kaynak"\n'
            f"    parametreler = {parametreler}\n"
            "    def calistir(self, girdi, baglam) -> str:\n"
            f"{govde}\n"
        )

    def test_healthy_node_passes_all_stages(self):
        rapor = self._dene(
            self._node('        return girdi.parametre("a")'), {"a": "değer"}
        )
        self.assertTrue(rapor.gecti, rapor.ozet())
        self.assertEqual([k.ad for k in rapor.kademeler],
                         ["yukle", "bos_girdi", "sahte_model", "gercek"])

    def test_infinite_loop_is_killed_not_hung(self):
        """B-01: sonsuz döngü süreci kilitlememeli."""
        rapor = self._dene(
            self._node("        while True:\n            pass", "{}"),
            zaman_asimi=3,
        )
        self.assertFalse(rapor.gecti)
        self.assertIn("bitmedi", rapor.ilk_hata.mesaj)

    def test_missing_import_fails_at_load(self):
        kod = "import yokboyle_modul_xyz\n" + self._node('        return "x"')
        rapor = self._dene(kod)
        self.assertFalse(rapor.gecti)
        self.assertEqual(rapor.ilk_hata.ad, "yukle")

    def test_node_that_swallows_missing_input_is_caught(self):
        rapor = self._dene(
            self._node('        return girdi.parametreler.get("a", "")')
        )
        self.assertFalse(rapor.gecti)
        self.assertEqual(rapor.ilk_hata.ad, "bos_girdi")

    def test_non_string_return_is_caught(self):
        rapor = self._dene(self._node("        return 42"), {"a": "x"})
        self.assertFalse(rapor.gecti)

    def test_input_validation_is_not_treated_as_failure(self):
        """Uydurma girdiyi reddetmek doğru davranıştır, başarısızlık değil."""
        govde = (
            '        yol = girdi.parametre("a")\n'
            '        if yol != "gercek":\n'
            '            raise NodeHatasi("geçersiz girdi")\n'
            '        return "ok"'
        )
        rapor = self._dene(self._node(govde))
        self.assertTrue(rapor.gecti, rapor.ozet())
        self.assertIn("beklenen", rapor.kademeler[-1].mesaj)

    def test_crash_is_contained(self):
        rapor = self._dene(self._node("        return 1 / 0"), {"a": "x"})
        self.assertFalse(rapor.gecti)
        self.assertIn("ZeroDivisionError", rapor.ilk_hata.mesaj)


# --------------------------------------------------------------------- #
# S-03/S-04/S-07/S-09 · Akış
# --------------------------------------------------------------------- #
class TestUretimAkisi(unittest.TestCase):
    def test_all_questions_come_in_one_batch(self):
        """S-03: kullanıcı üç ayrı noktada bölünmemeli."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(tmp, cozumleme=IKI_IS)
            durum = hat.basla("notları metne çevir ve özetle")
            self.assertEqual(durum.asama, SORULAR)
            anahtarlar = [s.anahtar for s in durum.sorular]
            # "tekrar edecek mi" kaldırıldı: kullanıcı zaten /node yaz
            # yazmışsa istediği bellidir, soru karar üretmiyordu.
            self.assertNotIn("tekrar", anahtarlar)
            # "örnek girdi" de kaldırıldı: kullanıcıya iş yaptırmak
            # yerine örneği model üretir (tasarım zaten elimizde).
            self.assertEqual(anahtarlar, [], "kullanıcıya soru sorulmamalı")

    def test_existing_node_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(tmp, cozumleme=IKI_IS)
            hat.basla("x")
            durum = hat.cevapla({"tekrar": "evet"})
            self.assertEqual(durum.asama, ONAY)
            self.assertIn("resim_metne", durum.mesaj)
            self.assertNotIn("ozet", durum.mesaj)

    def test_one_off_work_writes_nothing(self):
        """S-04: 'hayır' denince hiç model çağrılmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, model, nodes = hat_kur(tmp, cozumleme=IKI_IS)
            hat.basla("x")
            durum = hat.cevapla({"tekrar": "hayır"})
            self.assertEqual(durum.asama, IPTAL)
            self.assertEqual(model.yazim_sayisi, 0)
            self.assertEqual(list(nodes.glob("resim_metne*.py")), [])

    def test_memory_evidence_replaces_the_question(self):
        """S-04: kanıt varsa beyan istenmez."""

        class SahteHafiza:
            def read_index(self):
                return {"ders_notlari": "ders notu resimlerini metne çevirme"}

        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(tmp, cozumleme=IKI_IS, hafiza=SahteHafiza())
            durum = hat.basla("ders notu resimlerini metne çevir")
            self.assertTrue(durum.gecmis_kaniti)
            self.assertNotIn("tekrar", [s.anahtar for s in durum.sorular])

    def test_partial_overlap_asks_the_user(self):
        """S-07: 'var ama yetmiyor' üçüncü bir haldir."""
        cozumleme = {
            "isler": [
                {
                    "ad": "ders_notu_ozet",
                    "aciklama": "Ders notu biçiminde özet",
                    "durum": "yetersiz",
                    "mevcut": "metin_ozetle",
                    "eksik": "ders notu biçimi",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(tmp, cozumleme=cozumleme)
            durum = hat.basla("ders notu özeti çıkar")
            sorular = [s for s in durum.sorular if s.anahtar.startswith("yetersiz:")]
            self.assertEqual(len(sorular), 1)
            self.assertIn("metin_ozetle", sorular[0].metin)

    def test_choosing_existing_node_skips_writing(self):
        cozumleme = {
            "isler": [
                {
                    "ad": "ders_notu_ozet",
                    "aciklama": "x",
                    "durum": "yetersiz",
                    "mevcut": "metin_ozetle",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            hat, model, _ = hat_kur(tmp, cozumleme=cozumleme)
            hat.basla("x")
            durum = hat.cevapla(
                {"tekrar": "evet", "yetersiz:ders_notu_ozet": "mevcudu kullan"}
            )
            self.assertEqual(durum.asama, IPTAL)
            self.assertEqual(model.yazim_sayisi, 0)

    def test_cost_is_shown_before_writing(self):
        """S-09: kullanıcı ne kadar bekleyeceğini bilmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(tmp, cozumleme=IKI_IS)
            hat.basla("x")
            durum = hat.cevapla({"tekrar": "evet"})
            self.assertIn("ağır model çağrısı", durum.maliyet)

    def test_hallucinated_existing_node_is_ignored(self):
        cozumleme = {
            "isler": [
                {"ad": "x", "aciklama": "y", "durum": "var", "mevcut": "yok_boyle"}
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(tmp, cozumleme=cozumleme)
            durum = hat.basla("x")
            self.assertEqual(durum.isler[0].durum, YOK)


# --------------------------------------------------------------------- #
# S-02 · Başarısızlık politikası
# --------------------------------------------------------------------- #
class TestYenidenDeneme(unittest.TestCase):
    BOZUK = tasarim(
        calistir_kodu=(
            "    def calistir(self, girdi, baglam) -> str:\n"
            "        return 1 / 0\n"
        )
    )

    def test_gives_up_after_three_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(
                tmp,
                cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]},
                tasarimlar=[self.BOZUK] * 3,
            )
            hat.basla("x")
            hat.cevapla({"tekrar": "evet"})
            sonuc = hat.onayla().sonuclar[0]
            self.assertFalse(sonuc.basarili)
            self.assertEqual(sonuc.deneme_sayisi, 3)

    def test_each_retry_changes_a_different_variable(self):
        """S-02: ikinci yönerge 'aynısını düzelt' değil 'yaklaşımı değiştir'."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, model, _ = hat_kur(
                tmp,
                cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]},
                tasarimlar=[self.BOZUK] * 3,
            )
            hat.basla("x")
            hat.cevapla({"tekrar": "evet"})
            hat.onayla()
            self.assertEqual(len(model.yonergeler), 2)
            self.assertIn("Aynı yaklaşımı koru", model.yonergeler[0])
            self.assertIn("Yaklaşımı DEĞİŞTİR", model.yonergeler[1])

    def test_failed_attempt_does_not_block_the_next_one(self):
        """Başarısız denemenin dosyası kendi adıyla çakışmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(
                tmp,
                cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]},
                tasarimlar=[self.BOZUK, tasarim()],
            )
            hat.basla("x")
            hat.cevapla({"tekrar": "evet"})
            sonuc = hat.onayla().sonuclar[0]
            self.assertTrue(sonuc.basarili, sonuc.sorunlar)
            self.assertFalse(any("zaten var" in s for s in sonuc.sorunlar))

    def test_last_failed_attempt_is_kept_for_inspection(self):
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, nodes = hat_kur(
                tmp,
                cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]},
                tasarimlar=[self.BOZUK] * 3,
            )
            hat.basla("x")
            hat.cevapla({"tekrar": "evet"})
            hat.onayla()
            self.assertTrue(list(nodes.glob("resim_metne*.py")))

    def test_node_is_always_tried_with_a_generated_input(self):
        """
        Örnek girdi artık kullanıcıdan istenmiyor, model üretiyor —
        yani her Node bir girdiyle deneniyor.
        """
        with tempfile.TemporaryDirectory() as tmp:
            hat, _, _ = hat_kur(
                tmp, cozumleme={"isler": [{"ad": "x", "aciklama": "y", "durum": "yok"}]}
            )
            hat.basla("x")
            hat.cevapla({})
            sonuc = hat.onayla().sonuclar[0]
            self.assertTrue(sonuc.basarili)
            self.assertIn("çalıştı", sonuc.mesaj)


# --------------------------------------------------------------------- #
# Model hatası gövdeyi düşürmemeli (canlı koşturmada çıktı)
# --------------------------------------------------------------------- #
class TestModelHatasi(unittest.TestCase):
    class PatlayanModel:
        def decide(self, prompt, agirlik="hafif"):
            return json.dumps(
                {"isler": [{"ad": "", "aciklama": "kelime sayan bir node",
                            "durum": "yok"}]}
            )

        def send(self, messages, on_token=None, agirlik="hafif"):
            from core.error_handling import ModelError

            raise ModelError("Read timed out. (read timeout=120)")

    def test_model_timeout_does_not_crash_the_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            nodes = Path(tmp) / "nodes"
            nodes.mkdir()
            model = self.PatlayanModel()
            hat = UretimHatti(
                node_yazar=NodeYazar(nodes_kok=nodes, model_client=model,
                                     dogrudan=True),
                node_defteri=NodeDefteri(),
                deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=5),
                model_client=model,
            )
            hat.basla("kelime sayan node")
            hat.cevapla({"tekrar": "evet"})
            durum = hat.onayla()      # eskiden burada ModelError fırlıyordu
            sonuc = durum.sonuclar[0]
            self.assertFalse(sonuc.basarili)
            self.assertEqual(sonuc.deneme_sayisi, 3)
            self.assertIn("timeout", sonuc.mesaj.lower() + " ".join(sonuc.sorunlar).lower())

    def test_job_without_a_name_gets_one(self):
        """Model 'ad' vermezse iş '(isimsiz)' kalmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            nodes = Path(tmp) / "nodes"
            nodes.mkdir()
            model = self.PatlayanModel()
            hat = UretimHatti(
                node_yazar=NodeYazar(nodes_kok=nodes, model_client=model,
                                     dogrudan=True),
                node_defteri=NodeDefteri(),
                deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=5),
                model_client=model,
            )
            durum = hat.basla("kelime sayan node")
            self.assertTrue(durum.isler[0].ad)
            self.assertNotIn("isimsiz", durum.isler[0].ad)


# --------------------------------------------------------------------- #
# Başarısız denemeler diskte birikmemeli
# --------------------------------------------------------------------- #
class TestDenemeTemizligi(unittest.TestCase):
    """
    Canlı koşturmada üç deneme üç dosya bırakıyordu (sayi_topla +
    iki_sayiyi_topla, ekran_goruntusu_al + ekran_resmi_al) ve hepsi
    bir sonraki açılışta yükleniyordu.
    """

    SONSUZ = (
        "    def calistir(self, girdi, baglam) -> str:\n"
        "        while True:\n"
        "            pass\n"
    )
    IYI = (
        "    def calistir(self, girdi, baglam) -> str:\n"
        '        return girdi.parametre("a")\n'
    )

    class Model:
        def __init__(self, tasarimlar):
            self.tasarimlar = list(tasarimlar)

        def decide(self, prompt, agirlik="hafif"):
            return json.dumps(
                {"isler": [{"ad": "topla", "aciklama": "toplar", "durum": "yok"}]}
            )

        def send(self, messages, on_token=None, agirlik="hafif"):
            return json.dumps(self.tasarimlar.pop(0), ensure_ascii=False)

    def _tasarim(self, ad, kod):
        return {
            "ad": ad,
            "tetik_ifadesi": "X gerektiğinde.",
            "aciklama": "x",
            "agirlik": "hafif",
            "gerekce": "tek adım, tek kaynak",
            "tur": "plugin",
            "menu": "",
            "etiket": "",
            "parametreler": {"a": "x"},
            "ek_importlar": [],
            "calistir_kodu": kod,
        }

    def _kur(self, tmp, tasarimlar):
        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        model = self.Model(tasarimlar)
        hat = UretimHatti(
            node_yazar=NodeYazar(nodes_kok=nodes, model_client=model, dogrudan=True),
            node_defteri=NodeDefteri(),
            deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=4),
            model_client=model,
        )
        hat.basla("iki sayı toplayan node")
        hat.cevapla({"tekrar": "evet"})
        return hat.onayla(), nodes

    def test_only_the_last_attempt_stays_on_disk(self):
        """Model her denemede farklı ad seçse bile tek dosya kalmalı."""
        with tempfile.TemporaryDirectory() as tmp:
            durum, nodes = self._kur(
                tmp,
                [
                    self._tasarim("sayi_topla", self.SONSUZ),
                    self._tasarim("iki_sayiyi_topla", self.SONSUZ),
                    self._tasarim("toplama", self.IYI),
                ],
            )
            self.assertTrue(durum.sonuclar[0].basarili)
            dosyalar = sorted(p.name for p in nodes.glob("*.py"))
            self.assertEqual(dosyalar, ["toplama.py"])

    def test_failed_run_also_leaves_only_one_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            durum, nodes = self._kur(
                tmp, [self._tasarim(f"deneme_{i}", self.SONSUZ) for i in range(3)]
            )
            self.assertFalse(durum.sonuclar[0].basarili)
            self.assertEqual(len(list(nodes.glob("*.py"))), 1)

    def test_single_attempt_keeps_its_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            durum, nodes = self._kur(tmp, [self._tasarim("topla", self.IYI)])
            self.assertTrue(durum.sonuclar[0].basarili)
            self.assertEqual([p.name for p in nodes.glob("*.py")], ["topla.py"])


if __name__ == "__main__":
    unittest.main()
