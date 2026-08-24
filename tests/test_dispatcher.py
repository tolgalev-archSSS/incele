"""
Dispatcher testleri.

Gerçek model çağrılmaz. Karar Modu yerine, ne döndüreceğini testin
belirlediği sahte bir istemci konur — böylece "model bozuk JSON
döndürdü" gibi durumlar da sınanabilir.

Dikkat: bu testler boruların doğru bağlandığını doğrular, modelin DOĞRU
Node'u seçtiğini doğrulayamaz. O ancak gerçek modelle görülür.
"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dispatcher import Dispatcher  # noqa: E402
from core.node import Node, NodeHatasi, YenidenPlanla  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.slot import SlotContext  # noqa: E402
from core.tetikleyiciler import TetikDefteri, Tetikleyici  # noqa: E402

FIILLER = ["yap", "oluştur", "özetle", "oku", "ara"]


class SahteIstemci:
    """decide() ne döndürecekse testte verilir; send() Node'lar için."""

    def __init__(self, kararlar=None, cevap="model cevabı"):
        self.kararlar = list(kararlar or [])
        self.cevap = cevap
        self.karar_sayisi = 0
        self.gonderilen_agirliklar = []

    def decide(self, prompt, agirlik="hafif"):
        self.karar_sayisi += 1
        if not self.kararlar:
            return '{"adimlar": []}'
        return self.kararlar.pop(0)

    def send(self, messages, on_token=None, agirlik="hafif"):
        self.gonderilen_agirliklar.append(agirlik)
        return self.cevap


def node_yap(ad, agirlik="hafif", calistir=None, parametreler=None, tetik=None):
    return type(
        "N",
        (Node,),
        dict(
            ad=ad,
            tetik_ifadesi=tetik or f"{ad} işi gerektiğinde.",
            agirlik=agirlik,
            gerekce="tek adım, tek kaynak, dallanma yok",
            parametreler=parametreler or {},
            calistir=calistir or (lambda self, g, b: f"{ad} tamam"),
        ),
    )()


def kur(nodelar=(), tetikler=(), istemci=None, azami_adim=5):
    defter = NodeDefteri()
    for n in nodelar:
        defter.kaydet(n)
    tdefter = TetikDefteri()
    for t in tetikler:
        tdefter.ekle(t)
    istemci = istemci or SahteIstemci()
    disp = Dispatcher(
        model_client=istemci,
        node_defteri=defter,
        tetik_defteri=tdefter,
        azami_adim=azami_adim,
        eylem_fiilleri=FIILLER,
        bildir=lambda m: None,
    )
    return disp, istemci, defter


def calistir(disp, metin):
    return disp.before_model(SlotContext(user_input=metin, messages=[]))


# --------------------------------------------------------------------- #
# Üç yol
# --------------------------------------------------------------------- #
class TestUcYol(unittest.TestCase):
    def test_plain_chat_never_reaches_the_decision_model(self):
        """En kritik davranış: 'nasılsın' karar modeli çağırmamalı."""
        disp, istemci, _ = kur(nodelar=[node_yap("ozetle")])
        self.assertIsNone(calistir(disp, "merhaba nasılsın"))
        self.assertEqual(istemci.karar_sayisi, 0)

    def test_action_verb_opens_the_decision_path(self):
        istemci = SahteIstemci(
            kararlar=['{"adimlar": [{"node": "ozetle", "parametreler": {}}]}']
        )
        disp, istemci, _ = kur(nodelar=[node_yap("ozetle")], istemci=istemci)
        self.assertEqual(calistir(disp, "şunu özetle bakalım"), "ozetle tamam")
        self.assertEqual(istemci.karar_sayisi, 1)

    def test_trigger_runs_node_without_any_model_decision(self):
        node = node_yap("ekran_al", parametreler={"konu": "ne çekilecek"})
        disp, istemci, _ = kur(
            nodelar=[node],
            tetikler=[
                Tetikleyici(
                    de="ekran görüntüsü al",
                    calistir="ekran_al",
                    parametreler={"konu": "{kalan}"},
                )
            ],
        )
        self.assertEqual(calistir(disp, "Ekran görüntüsü al masaüstü"), "ekran_al tamam")
        self.assertEqual(istemci.karar_sayisi, 0, "tetikleyici modeli çağırmamalı")

    def test_trigger_passes_the_remainder_as_parameter(self):
        gorulen = {}

        def calistir_fn(self, girdi, baglam):
            gorulen.update(girdi.parametreler)
            return "ok"

        disp, _, _ = kur(
            nodelar=[node_yap("derin_arama", calistir=calistir_fn)],
            tetikler=[
                Tetikleyici(
                    de="derin ara",
                    calistir="derin_arama",
                    parametreler={"konu": "{kalan}"},
                )
            ],
        )
        calistir(disp, "derin ara yapay zeka güvenliği")
        self.assertEqual(gorulen["konu"], "yapay zeka güvenliği")

    def test_longer_trigger_wins_over_shorter_one(self):
        disp, _, _ = kur(
            nodelar=[node_yap("basit_ara"), node_yap("derin_arama")],
            tetikler=[
                Tetikleyici(de="ara", calistir="basit_ara"),
                Tetikleyici(de="derin ara", calistir="derin_arama"),
            ],
        )
        self.assertEqual(calistir(disp, "derin ara bir şey"), "derin_arama tamam")

    def test_trigger_only_matches_at_the_start(self):
        disp, istemci, _ = kur(
            nodelar=[node_yap("ekran_al")],
            tetikler=[Tetikleyici(de="ekran görüntüsü al", calistir="ekran_al")],
        )
        # Cümlenin ortasında geçiyor: tetiklenmemeli
        sonuc = calistir(disp, "acaba ekran görüntüsü al mı demeliyim")
        self.assertNotEqual(sonuc, "ekran_al tamam")

    def test_trigger_pointing_to_missing_node_is_reported(self):
        disp, _, _ = kur(tetikler=[Tetikleyici(de="şunu yap", calistir="yok_boyle")])
        sonuc = calistir(disp, "şunu yap")
        self.assertIn("kayıtlı değil", sonuc)


# --------------------------------------------------------------------- #
# Eylem fiili sezgiseli
# --------------------------------------------------------------------- #
class TestEylemFiili(unittest.TestCase):
    def setUp(self):
        self.disp, self.istemci, _ = kur(nodelar=[node_yap("x")])

    def test_verb_with_suffix_is_detected(self):
        for cumle in ["şunu oluşturur musun", "bir dosya oku", "bunu özetle"]:
            self.assertTrue(self.disp._eylem_var(cumle), cumle)

    def test_false_friend_is_not_a_verb(self):
        """'yapay zeka' cümlesi 'yap' fiili sayılmamalı."""
        self.assertFalse(self.disp._eylem_var("yapay zeka nedir"))
        self.assertFalse(self.disp._eylem_var("araba nasıl çalışır"))


# --------------------------------------------------------------------- #
# Plan doğrulama
# --------------------------------------------------------------------- #
class TestPlanDogrulama(unittest.TestCase):
    def test_hallucinated_node_is_rejected(self):
        istemci = SahteIstemci(
            kararlar=[
                '{"adimlar": [{"node": "uydurma_node", "parametreler": {}}]}',
                '{"adimlar": [{"node": "uydurma_node", "parametreler": {}}]}',
            ]
        )
        disp, istemci, _ = kur(nodelar=[node_yap("gercek")], istemci=istemci)
        self.assertIsNone(calistir(disp, "bir şey yap"), "sohbete düşmeliydi")
        self.assertEqual(istemci.karar_sayisi, 2, "bir kez daha sorulmalıydı")

    def test_broken_json_is_retried_once_then_succeeds(self):
        istemci = SahteIstemci(
            kararlar=[
                "bu json değil ki",
                '{"adimlar": [{"node": "gercek", "parametreler": {}}]}',
            ]
        )
        disp, istemci, _ = kur(nodelar=[node_yap("gercek")], istemci=istemci)
        self.assertEqual(calistir(disp, "bir şey yap"), "gercek tamam")
        self.assertEqual(istemci.karar_sayisi, 2)

    def test_json_wrapped_in_text_is_recovered(self):
        istemci = SahteIstemci(
            kararlar=['İşte plan:\n```json\n{"adimlar": [{"node": "gercek"}]}\n```']
        )
        disp, _, _ = kur(nodelar=[node_yap("gercek")], istemci=istemci)
        self.assertEqual(calistir(disp, "bir şey yap"), "gercek tamam")

    def test_plan_longer_than_limit_is_rejected(self):
        uzun = ", ".join(['{"node": "gercek"}'] * 9)
        istemci = SahteIstemci(kararlar=["{\"adimlar\": [%s]}" % uzun] * 2)
        disp, _, _ = kur(nodelar=[node_yap("gercek")], istemci=istemci, azami_adim=5)
        self.assertIsNone(calistir(disp, "bir şey yap"))

    def test_empty_plan_falls_back_to_chat(self):
        istemci = SahteIstemci(kararlar=['{"adimlar": []}'] * 2)
        disp, _, _ = kur(nodelar=[node_yap("gercek")], istemci=istemci)
        self.assertIsNone(calistir(disp, "bir şey yap"))


# --------------------------------------------------------------------- #
# Zincir
# --------------------------------------------------------------------- #
class TestZincir(unittest.TestCase):
    def test_output_of_one_node_becomes_input_of_the_next(self):
        gorulen = {}

        def ikinci(self, girdi, baglam):
            gorulen["girdi"] = girdi.metin
            return "İKİNCİ SONUÇ"

        istemci = SahteIstemci(
            kararlar=[
                '{"adimlar": [{"node": "birinci"}, {"node": "ikinci"}]}'
            ]
        )
        disp, _, _ = kur(
            nodelar=[
                node_yap("birinci", calistir=lambda s, g, b: "BİRİNCİ ÇIKTI"),
                node_yap("ikinci", calistir=ikinci),
            ],
            istemci=istemci,
        )
        sonuc = calistir(disp, "bir şey yap")
        self.assertEqual(gorulen["girdi"], "BİRİNCİ ÇIKTI")
        self.assertIn("İKİNCİ SONUÇ", sonuc)

    def test_single_node_result_is_returned_without_noise(self):
        istemci = SahteIstemci(kararlar=['{"adimlar": [{"node": "tek"}]}'])
        disp, _, _ = kur(
            nodelar=[node_yap("tek", calistir=lambda s, g, b: "SADE SONUÇ")],
            istemci=istemci,
        )
        self.assertEqual(calistir(disp, "bir şey yap"), "SADE SONUÇ")

    def test_error_mid_chain_reports_partial_work_transparently(self):
        """Bölüm 14.3: tamamlananlar gizlenmez, hangi adımda patladığı söylenir."""

        def patlayan(self, girdi, baglam):
            raise NodeHatasi("dosya bulunamadı")

        istemci = SahteIstemci(
            kararlar=['{"adimlar": [{"node": "iyi"}, {"node": "kotu"}]}']
        )
        disp, _, _ = kur(
            nodelar=[
                node_yap("iyi", calistir=lambda s, g, b: "TAMAMLANAN İŞ"),
                node_yap("kotu", calistir=patlayan),
            ],
            istemci=istemci,
        )
        sonuc = calistir(disp, "bir şey yap")
        self.assertIn("TAMAMLANAN İŞ", sonuc, "kısmi sonuç atılmamalı")
        self.assertIn("kotu", sonuc, "hangi adımda patladığı söylenmeli")
        self.assertIn("DURDU", sonuc)
        self.assertNotIn("tamamlandı", sonuc.lower())

    def test_unexpected_exception_is_also_contained(self):
        def patlayan(self, girdi, baglam):
            raise ZeroDivisionError("beklenmedik")

        istemci = SahteIstemci(kararlar=['{"adimlar": [{"node": "kotu"}]}'])
        disp, _, _ = kur(nodelar=[node_yap("kotu", calistir=patlayan)], istemci=istemci)
        sonuc = calistir(disp, "bir şey yap")
        self.assertIn("DURDU", sonuc)


# --------------------------------------------------------------------- #
# Ağırlık ve yeniden planlama
# --------------------------------------------------------------------- #
class TestAgirlikVeYenidenPlan(unittest.TestCase):
    def test_node_runs_with_its_own_weight(self):
        def modelli(self, girdi, baglam):
            return baglam.modele_sor("soru")

        istemci = SahteIstemci(kararlar=['{"adimlar": [{"node": "agir_is"}]}'])
        disp, istemci, _ = kur(
            nodelar=[node_yap("agir_is", agirlik="agir", calistir=modelli)],
            istemci=istemci,
        )
        calistir(disp, "bir şey yap")
        self.assertEqual(istemci.gonderilen_agirliklar, ["agir"])

    def test_replan_is_honoured_and_counted_against_the_budget(self):
        """Bölüm 14.4: yeniden planlama adım bütçesinden düşülür."""
        cagri = {"sayi": 0}

        def sinifla(self, girdi, baglam):
            cagri["sayi"] += 1
            raise YenidenPlanla("bu aslında kod yazma işiymiş", "kod yaz")

        istemci = SahteIstemci(
            kararlar=[
                '{"adimlar": [{"node": "sinifla"}]}',   # ilk plan
                '{"adimlar": [{"node": "sinifla"}]}',   # yeniden plan (aynı)
                '{"adimlar": [{"node": "sinifla"}]}',
                '{"adimlar": [{"node": "sinifla"}]}',
                '{"adimlar": [{"node": "sinifla"}]}',
                '{"adimlar": [{"node": "sinifla"}]}',
            ]
        )
        disp, _, _ = kur(
            nodelar=[node_yap("sinifla", calistir=sinifla)],
            istemci=istemci,
            azami_adim=3,
        )
        sonuc = calistir(disp, "bir şey yap")
        self.assertLessEqual(cagri["sayi"], 3, "sınır yeniden planlayarak dolanılmamalı")
        self.assertIn("sınır", sonuc)

    def test_replan_can_switch_to_a_different_node(self):
        def sinifla(self, girdi, baglam):
            raise YenidenPlanla("aslında özetleme işi", "özetle şunu")

        istemci = SahteIstemci(
            kararlar=[
                '{"adimlar": [{"node": "sinifla"}]}',
                '{"adimlar": [{"node": "gercek_is"}]}',
            ]
        )
        disp, _, _ = kur(
            nodelar=[
                node_yap("sinifla", calistir=sinifla),
                node_yap("gercek_is", calistir=lambda s, g, b: "DOĞRU SONUÇ"),
            ],
            istemci=istemci,
            azami_adim=5,
        )
        self.assertIn("DOĞRU SONUÇ", calistir(disp, "bir şey yap"))


# --------------------------------------------------------------------- #
# Tetikleyici dosyası
# --------------------------------------------------------------------- #
class TestTetikDosyasi(unittest.TestCase):
    def test_file_is_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "tetikleyiciler.yaml"
            yol.write_text(
                "- de: derin ara\n"
                "  calistir: derin_arama\n"
                "  parametreler:\n"
                '    konu: "{kalan}"\n',
                encoding="utf-8",
            )
            defter = TetikDefteri()
            defter.yukle(yol)
            self.assertEqual(len(defter), 1)
            e = defter.eslestir("Derin ara: kuantum bilgisayarlar")
            self.assertIsNotNone(e)
            self.assertEqual(e.node_adi, "derin_arama")
            self.assertEqual(e.parametreler["konu"], "kuantum bilgisayarlar")

    def test_broken_file_does_not_bring_the_body_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "tetikleyiciler.yaml"
            yol.write_text("{{{ bozuk", encoding="utf-8")
            defter = TetikDefteri()
            defter.yukle(yol)
            self.assertEqual(len(defter), 0)
            self.assertTrue(defter.redler)

    def test_missing_file_is_not_an_error(self):
        defter = TetikDefteri()
        defter.yukle(Path("/yok/boyle/tetik.yaml"))
        self.assertEqual(len(defter), 0)

    def test_remainder_is_taken_from_the_original_text(self):
        """Sadeleştirme dosya yolunu bozmamalı: 'a.txt' -> 'a txt' olmasın."""
        defter = TetikDefteri()
        defter.ekle(
            Tetikleyici(
                de="dosyayı oku",
                calistir="dosya_oku",
                parametreler={"dosya_yolu": "{kalan}"},
            )
        )
        e = defter.eslestir("Dosyayı oku /tmp/klasor/deneme.txt")
        self.assertEqual(e.parametreler["dosya_yolu"], "/tmp/klasor/deneme.txt")

    def test_matching_ignores_turkish_diacritics(self):
        """Türkçe karaktersiz yazan da tetikleyiciyi kullanabilmeli."""
        defter = TetikDefteri()
        defter.ekle(Tetikleyici(de="dosyayı oku", calistir="dosya_oku"))
        self.assertIsNotNone(defter.eslestir("dosyayi oku sey"))
        self.assertIsNotNone(defter.eslestir("DOSYAYI OKU sey"))

    def test_partial_word_does_not_match(self):
        defter = TetikDefteri()
        defter.ekle(Tetikleyici(de="ara", calistir="arama"))
        self.assertIsNone(defter.eslestir("araba nasıl çalışır"))

    def test_duplicate_trigger_is_rejected(self):
        defter = TetikDefteri()
        self.assertTrue(defter.ekle(Tetikleyici(de="ara", calistir="a")))
        self.assertFalse(defter.ekle(Tetikleyici(de="Ara ", calistir="b")))


# --------------------------------------------------------------------- #
# Araç farkındalığı — canlı koşturmada çıkan boşluk
# --------------------------------------------------------------------- #
class TestAracFarkindaligi(unittest.TestCase):
    """
    Canlı koşturmada "deneme.txt dosyasında ne yazıyor" cümlesi
    Dispatcher'a hiç uğramadı (fiil listede yok) ve model "dosyalara
    erişemem" dedi — elinde dosya_oku Node'u varken.
    """

    def _kur(self, plan=None):
        return kur(
            nodelar=[
                node_yap("dosya_oku", tetik="Bir dosyanın içeriğini okumak gerektiğinde."),
                node_yap("metin_ozetle", tetik="Bir metni özetlemek gerektiğinde."),
            ],
            istemci=SahteIstemci(kararlar=[plan] if plan else []),
        )

    def test_strong_node_match_triggers_without_a_verb(self):
        plan = '{"adimlar": [{"node": "dosya_oku", "parametreler": {}}]}'
        disp, istemci, _ = self._kur(plan)
        sonuc = calistir(disp, "deneme.txt dosyasında ne yazıyor")
        self.assertEqual(sonuc, "dosya_oku tamam")
        self.assertEqual(istemci.karar_sayisi, 1)

    def test_plain_chat_still_skips_the_decision_model(self):
        for cumle in ("merhaba nasılsın", "hava nasıl bugün", "yapay zeka nedir"):
            disp, istemci, _ = self._kur()
            self.assertIsNone(calistir(disp, cumle), cumle)
            self.assertEqual(istemci.karar_sayisi, 0, cumle)

    def test_falling_back_to_chat_tells_the_model_about_its_tools(self):
        disp, _, _ = self._kur()
        ctx = SlotContext(user_input="deneme.txt dosyasında ne yazıyor", messages=[])
        self.assertIsNone(disp.before_model(ctx))
        self.assertTrue(ctx.extra_context, "araç bağlamı eklenmeliydi")
        blok = ctx.extra_context[0]
        self.assertIn("dosya_oku", blok)
        self.assertIn("erişimim yok", blok.lower().replace("erişim yok", "erişimim yok"))

    def test_tool_context_is_added_only_once(self):
        """add_system biriktirir; her mesajda eklemek sistem mesajını şişirir."""
        disp, _, _ = self._kur()
        ilk = SlotContext(user_input="deneme.txt dosyasında ne yazıyor", messages=[])
        disp.before_model(ilk)
        self.assertTrue(ilk.extra_context)

        ikinci = SlotContext(user_input="peki bu dosyada ne var", messages=[])
        disp.before_model(ikinci)
        self.assertFalse(ikinci.extra_context, "ikinci kez eklenmemeli")


class TestTurkceEslesme(unittest.TestCase):
    def test_suffixes_do_not_break_matching(self):
        from core.yardimci import ortusme_puani

        for cumle in (
            "dosyasında ne yazıyor",
            "dosyayı açar mısın",
            "dosyanın içeriği ne",
        ):
            self.assertGreaterEqual(
                ortusme_puani(cumle, "dosya_oku", "Bir dosyanın içeriğini okumak gerektiğinde."),
                2,
                cumle,
            )

    def test_unrelated_sentences_score_zero(self):
        from core.yardimci import ortusme_puani

        for cumle in ("merhaba nasılsın", "hava nasıl", "teşekkür ederim"):
            self.assertEqual(
                ortusme_puani(cumle, "dosya_oku", "Bir dosyanın içeriğini okumak gerektiğinde."),
                0,
                cumle,
            )

    def test_name_match_weighs_more_than_description(self):
        from core.yardimci import ortusme_puani

        ad_puani = ortusme_puani("resim işle", "resim_isle", "başka bir şey")
        aciklama_puani = ortusme_puani("resim işle", "abc_xyz", "resim işleme yapar")
        self.assertGreater(ad_puani, aciklama_puani)


# --------------------------------------------------------------------- #
# Günlük: adım adım kayıt
# --------------------------------------------------------------------- #
class TestGunlukKaydi(unittest.TestCase):
    def _kur(self, tmp, plan=None, tetikler=()):
        from core.gunluk import Gunluk
        from pathlib import Path as _Path

        gunluk = Gunluk(_Path(tmp))
        defter = NodeDefteri()
        defter.kaydet(node_yap("dosya_oku", tetik="Bir dosyanın içeriğini okumak gerektiğinde."))
        defter.kaydet(node_yap("metin_ozetle", tetik="Bir metni özetlemek gerektiğinde."))
        tdefter = TetikDefteri()
        for t in tetikler:
            tdefter.ekle(t)
        disp = Dispatcher(
            model_client=SahteIstemci(kararlar=[plan] if plan else []),
            node_defteri=defter,
            tetik_defteri=tdefter,
            eylem_fiilleri=FIILLER,
            bildir=lambda m: None,
            gunluk=gunluk,
        )
        return disp, gunluk

    def _metin(self, gunluk):
        gunluk.kapat()
        return gunluk.yol.read_text(encoding="utf-8")

    def test_plan_is_recorded_with_its_reason(self):
        plan = (
            '{"adimlar": [{"node": "dosya_oku"}, {"node": "metin_ozetle"}],'
            ' "gerekce": "önce oku sonra özetle"}'
        )
        with tempfile.TemporaryDirectory() as tmp:
            disp, gunluk = self._kur(tmp, plan)
            calistir(disp, "dosyayı oku ve özetle")
            metin = self._metin(gunluk)
            self.assertIn("plan: dosya_oku → metin_ozetle", metin)
            self.assertIn("önce oku sonra özetle", metin)

    def test_each_step_is_timestamped_with_its_duration(self):
        plan = '{"adimlar": [{"node": "dosya_oku"}, {"node": "metin_ozetle"}]}'
        with tempfile.TemporaryDirectory() as tmp:
            disp, gunluk = self._kur(tmp, plan)
            calistir(disp, "dosyayı oku ve özetle")
            metin = self._metin(gunluk)
            self.assertIn("dosya_oku çalıştı [hafif]", metin)
            self.assertIn("metin_ozetle çalıştı [hafif]", metin)
            self.assertIn("sn)", metin)
            import re as _re

            self.assertGreaterEqual(len(_re.findall(r"\d{2}:\d{2}:\d{2}", metin)), 2)

    def test_trigger_match_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            disp, gunluk = self._kur(
                tmp, tetikler=[Tetikleyici(de="dosyayı oku", calistir="dosya_oku")]
            )
            calistir(disp, "dosyayı oku bir şey")
            metin = self._metin(gunluk)
            self.assertIn("tetikleyici", metin)
            self.assertIn("model kararı yok", metin)

    def test_node_failure_is_recorded_with_the_reason(self):
        def patlayan(self, girdi, baglam):
            from core.node import NodeHatasi

            raise NodeHatasi("dosya bulunamadı")

        plan = '{"adimlar": [{"node": "kotu"}]}'
        with tempfile.TemporaryDirectory() as tmp:
            disp, gunluk = self._kur(tmp, plan)
            disp.defter.kaydet(node_yap("kotu", calistir=patlayan))
            calistir(disp, "bir şey yap")
            metin = self._metin(gunluk)
            self.assertIn("kotu HATA: dosya bulunamadı", metin)

    def test_journal_is_optional(self):
        """Günlük yoksa Dispatcher çalışmaya devam eder."""
        disp, _, _ = kur(
            nodelar=[node_yap("dosya_oku")],
            istemci=SahteIstemci(kararlar=['{"adimlar": [{"node": "dosya_oku"}]}']),
        )
        self.assertEqual(calistir(disp, "dosyayı oku"), "dosya_oku tamam")


if __name__ == "__main__":
    unittest.main()
