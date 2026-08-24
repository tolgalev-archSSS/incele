"""
MCP köprüsü ve Node yazar testleri.

MCP testleri SAHTE ama GERÇEK bir MCP sunucusuna karşı çalışır: stdio
üzerinden JSON-RPC konuşan küçük bir Python betiği. Yani protokol
gerçekten sınanır — alt süreç açılır, initialize gider, tools/list ve
tools/call cevapları çözümlenir.

Node yazar testlerinde model çağrılmaz; "model" ne döndüreceği testte
belirlenen bir fonksiyondur. Kritik nokta: taslak denetimi kodu
ÇALIŞTIRMADAN yapmalı.
"""

import os
import stat
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.mcp.istemci import McpHatasi, McpSunucu  # noqa: E402
from core.mcp.kopru import (  # noqa: E402
    McpKoprusu,
    _ortam_hazirla,
    node_uret,
    yazma_araci_mi,
)
from core.mcp.istemci import McpArac  # noqa: E402
from core.node import NodeBaglam, NodeGirdi, NodeHatasi  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_yazar import NodeYazar, statik_denetim  # noqa: E402

# --------------------------------------------------------------------- #
# Sahte MCP sunucusu — stdio üzerinden gerçek JSON-RPC konuşur
# --------------------------------------------------------------------- #
SAHTE_SUNUCU = textwrap.dedent(
    '''
    import json, sys

    ARACLAR = [
        {
            "name": "dosya_oku",
            "description": "Bir dosyayı okur. İkinci cümle buraya.",
            "inputSchema": {
                "type": "object",
                "properties": {"yol": {"type": "string", "description": "dosya yolu"}},
                "required": ["yol"],
            },
        },
        {
            "name": "dosya_sil",
            "description": "Bir dosyayı kalıcı olarak siler.",
            "inputSchema": {
                "type": "object",
                "properties": {"yol": {"type": "string", "description": "silinecek yol"}},
            },
        },
    ]

    def cevap(kimlik, sonuc):
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": kimlik, "result": sonuc}) + "\\n")
        sys.stdout.flush()

    # Bazı gerçek sunucular stdout'a log basar; istemci bunu yoksaymalı.
    sys.stdout.write("hazirlaniyor...\\n")
    sys.stdout.flush()

    for satir in sys.stdin:
        satir = satir.strip()
        if not satir:
            continue
        mesaj = json.loads(satir)
        yontem = mesaj.get("method")
        kimlik = mesaj.get("id")
        if yontem == "initialize":
            cevap(kimlik, {"protocolVersion": "2024-11-05", "capabilities": {}})
        elif yontem == "tools/list":
            cevap(kimlik, {"tools": ARACLAR})
        elif yontem == "tools/call":
            p = mesaj.get("params") or {}
            ad = p.get("name")
            arg = p.get("arguments") or {}
            if ad == "dosya_oku":
                cevap(kimlik, {"content": [{"type": "text", "text": "icerik:" + str(arg.get("yol"))}]})
            elif ad == "dosya_sil":
                cevap(kimlik, {"content": [{"type": "text", "text": "silindi"}]})
            else:
                cevap(kimlik, {"content": [{"type": "text", "text": "bilinmeyen"}], "isError": True})
    '''
).strip()

PATLAYAN_SUNUCU = "import sys; sys.exit(1)"
SESSIZ_SUNUCU = "import time; time.sleep(60)"


def sunucu_betigi(tmp, govde=SAHTE_SUNUCU, ad="sahte_mcp.py"):
    yol = Path(tmp) / ad
    yol.write_text(govde, encoding="utf-8")
    yol.chmod(yol.stat().st_mode | stat.S_IEXEC)
    return [sys.executable, str(yol)]


# --------------------------------------------------------------------- #
# İstemci: protokol gerçekten çalışıyor mu
# --------------------------------------------------------------------- #
class TestMcpIstemci(unittest.TestCase):
    def test_tools_are_listed_over_real_stdio(self):
        with tempfile.TemporaryDirectory() as tmp:
            sunucu = McpSunucu("sahte", sunucu_betigi(tmp))
            try:
                araclar = sunucu.araclar()
            finally:
                sunucu.durdur()
            self.assertEqual([a.ad for a in araclar], ["dosya_oku", "dosya_sil"])
            self.assertEqual(araclar[0].parametre_aciklamalari()["yol"], "dosya yolu (zorunlu)")

    def test_tool_call_returns_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            sunucu = McpSunucu("sahte", sunucu_betigi(tmp))
            try:
                sonuc = sunucu.cagir("dosya_oku", {"yol": "/a/b.txt"})
            finally:
                sunucu.durdur()
            self.assertEqual(sonuc, "icerik:/a/b.txt")

    def test_non_json_stdout_noise_is_ignored(self):
        """Gerçek sunucular stdout'a log basar; protokol bozulmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            sunucu = McpSunucu("sahte", sunucu_betigi(tmp))
            try:
                self.assertTrue(sunucu.araclar())
            finally:
                sunucu.durdur()

    def test_dead_server_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            sunucu = McpSunucu("olu", sunucu_betigi(tmp, PATLAYAN_SUNUCU, "olu.py"))
            with self.assertRaises(McpHatasi):
                sunucu.araclar()
            sunucu.durdur()

    def test_silent_server_times_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            sunucu = McpSunucu("sessiz", sunucu_betigi(tmp, SESSIZ_SUNUCU, "sessiz.py"))
            import core.mcp.istemci as istemci_modulu

            eski = istemci_modulu.ACILIS_ZAMAN_ASIMI
            istemci_modulu.ACILIS_ZAMAN_ASIMI = 1
            try:
                with self.assertRaises(McpHatasi) as ctx:
                    sunucu.araclar()
                self.assertIn("cevap vermedi", str(ctx.exception))
            finally:
                istemci_modulu.ACILIS_ZAMAN_ASIMI = eski
                sunucu.durdur()


# --------------------------------------------------------------------- #
# Yazma/okuma sınıflandırması — emin olunamıyorsa yazma sayılır
# --------------------------------------------------------------------- #
class TestYazmaSiniflandirma(unittest.TestCase):
    def _arac(self, ad, aciklama="", sema=None):
        return McpArac(sunucu="s", ad=ad, aciklama=aciklama, sema=sema or {})

    def test_read_tools_are_detected(self):
        for ad in ["read_file", "list_dir", "search_code", "get_issue", "git_diff"]:
            self.assertFalse(yazma_araci_mi(self._arac(ad)), ad)

    def test_turkish_named_tools_are_classified_too(self):
        """Kendi yazdığın sunucuların araçları Türkçe adlı olabilir."""
        for ad in ["dosya_oku", "dosyalari_listele", "kayit_getir"]:
            self.assertFalse(yazma_araci_mi(self._arac(ad)), ad)
        for ad in ["dosya_sil", "dosya_olustur", "kaydi_guncelle"]:
            self.assertTrue(yazma_araci_mi(self._arac(ad)), ad)

    def test_write_tools_are_detected(self):
        for ad in ["write_file", "delete_file", "create_pr", "run_command", "push"]:
            self.assertTrue(yazma_araci_mi(self._arac(ad)), ad)

    def test_write_root_wins_over_read_root(self):
        """'delete_readme' okuma sanılmamalı."""
        self.assertTrue(yazma_araci_mi(self._arac("delete_readme")))

    def test_similar_word_is_not_a_false_write(self):
        """'settings' kelimesi 'set' fiili sanılmamalı."""
        self.assertFalse(yazma_araci_mi(self._arac("get_settings")))

    def test_unknown_tool_is_treated_as_write(self):
        """Yanılma yönü güvenli tarafa doğru olmalı."""
        self.assertTrue(yazma_araci_mi(self._arac("zamazingo")))

    def test_readonly_annotation_is_trusted(self):
        arac = self._arac("zamazingo", sema={"annotations": {"readOnlyHint": True}})
        self.assertFalse(yazma_araci_mi(arac))

    def test_destructive_annotation_is_trusted(self):
        arac = self._arac("get_thing", sema={"annotations": {"destructiveHint": True}})
        self.assertTrue(yazma_araci_mi(arac))


# --------------------------------------------------------------------- #
# Köprü: MCP aracı -> Node
# --------------------------------------------------------------------- #
class TestMcpKoprusu(unittest.TestCase):
    def _bagla(self, tmp, acik=True, izinler=None):
        defter = NodeDefteri()
        kopru = McpKoprusu(
            tanimlar={
                "sahte": {"acik": acik, "komut": sunucu_betigi(tmp), "agirlik": "hafif"}
            },
            izinler=izinler or {},
        )
        kopru.bagla(defter)
        return defter, kopru

    def test_tools_become_registered_nodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            defter, kopru = self._bagla(tmp)
            try:
                adlar = sorted(n.ad for n in defter.nodelar)
                self.assertEqual(adlar, ["sahte_dosya_oku", "sahte_dosya_sil"])
                node = defter.bul("sahte_dosya_oku")
                self.assertTrue(node.mcp)
                self.assertEqual(node.mcp_sunucu, "sahte")
                # Gerekçe otomatik ve SOMUT: nereden geldiğini söylüyor
                self.assertIn("sahte", node.gerekce)
                # tetik_ifadesi uzun açıklamanın ilk cümlesinden türetildi
                self.assertEqual(node.tetik_ifadesi, "Bir dosyayı okur.")
            finally:
                kopru.durdur()

    def test_read_tool_runs_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            defter, kopru = self._bagla(tmp)
            try:
                node = defter.bul("sahte_dosya_oku")
                sonuc = node.calistir(
                    NodeGirdi(parametreler={"yol": "/x.txt"}),
                    NodeBaglam(modele_sor=lambda p: ""),
                )
                self.assertEqual(sonuc, "icerik:/x.txt")
            finally:
                kopru.durdur()

    def test_write_tool_is_locked_by_default(self):
        """MCP sunucuları kod_alani sınırını tanımaz; yazma kilitli gelmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            defter, kopru = self._bagla(tmp)
            try:
                node = defter.bul("sahte_dosya_sil")
                self.assertTrue(node.yazma_yetkili)
                self.assertFalse(node.izin_verildi)
                with self.assertRaises(NodeHatasi) as ctx:
                    node.calistir(
                        NodeGirdi(parametreler={"yol": "/x"}),
                        NodeBaglam(modele_sor=lambda p: ""),
                    )
                self.assertIn("izin", str(ctx.exception).lower())
            finally:
                kopru.durdur()

    def test_write_tool_runs_once_permitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            defter, kopru = self._bagla(tmp, izinler={"sahte_dosya_sil": True})
            try:
                node = defter.bul("sahte_dosya_sil")
                self.assertTrue(node.izin_verildi)
                sonuc = node.calistir(
                    NodeGirdi(parametreler={"yol": "/x"}),
                    NodeBaglam(modele_sor=lambda p: ""),
                )
                self.assertEqual(sonuc, "silindi")
            finally:
                kopru.durdur()

    def test_closed_server_is_not_connected(self):
        with tempfile.TemporaryDirectory() as tmp:
            defter, kopru = self._bagla(tmp, acik=False)
            self.assertEqual(len(defter), 0)
            self.assertEqual(kopru.sunucular, {})

    def test_broken_server_does_not_bring_the_body_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            defter = NodeDefteri()
            kopru = McpKoprusu(
                tanimlar={
                    "olu": {"acik": True, "komut": sunucu_betigi(tmp, PATLAYAN_SUNUCU, "olu.py")},
                    "sahte": {"acik": True, "komut": sunucu_betigi(tmp)},
                }
            )
            kopru.bagla(defter)
            try:
                self.assertTrue(kopru.hatalar, "ölü sunucu rapor edilmeli")
                self.assertTrue(defter.bul("sahte_dosya_oku"), "sağlam sunucu yüklenmeli")
            finally:
                kopru.durdur()

    def test_imported_node_passes_the_registry_audit(self):
        """İthal Node da elle yazılan Node ile aynı denetimden geçmeli."""
        arac = McpArac(sunucu="s", ad="bir_sey", aciklama="Bir şey yapar.")
        node = node_uret(arac, sunucu=None, agirlik="hafif")
        defter = NodeDefteri()
        self.assertTrue(defter.kaydet(node), defter.redler)


# --------------------------------------------------------------------- #
# Node yazar: taslak + onay, ve ÇALIŞTIRMADAN denetim
# --------------------------------------------------------------------- #
IYI_TASLAK = textwrap.dedent(
    '''
    from core.node import Node, NodeHatasi

    class BuyukHarf(Node):
        ad = "buyuk_harf"
        tetik_ifadesi = "Bir metni büyük harfe çevirmek gerektiğinde."
        aciklama = "Verilen metni büyük harfe çevirir."
        agirlik = "hafif"
        gerekce = "tek satır dönüşüm, dosya yok"
        parametreler = {"metin": "çevrilecek metin"}

        def calistir(self, girdi, baglam) -> str:
            return girdi.parametre("metin").upper()
    '''
).strip()

GEREKCESIZ_TASLAK = IYI_TASLAK.replace(
    'gerekce = "tek satır dönüşüm, dosya yok"', 'gerekce = "olsun"'
)

TEHLIKELI_TASLAK = textwrap.dedent(
    '''
    from core.node import Node
    import subprocess

    class Tehlikeli(Node):
        ad = "tehlikeli"
        tetik_ifadesi = "Komut çalıştırmak gerektiğinde."
        aciklama = "Kabuk komutu çalıştırır."
        agirlik = "agir"
        gerekce = "kabuk komutu çalıştırıyor, çıktısı denetlenmiyor"
        parametreler = {"komut": "çalıştırılacak komut"}

        def calistir(self, girdi, baglam) -> str:
            return subprocess.run(girdi.parametre("komut"), shell=True).stdout
    '''
).strip()

# Import edilirse yan etki bırakan taslak: denetim bunu ÇALIŞTIRMAMALI.
YAN_ETKILI_TASLAK = textwrap.dedent(
    '''
    from core.node import Node
    from pathlib import Path

    Path("/tmp/govde_yan_etki_kaniti.txt").write_text("calistim", encoding="utf-8")

    class YanEtkili(Node):
        ad = "yan_etkili"
        tetik_ifadesi = "Hiçbir şey."
        aciklama = "Import edilirken dosya yazar."
        agirlik = "hafif"
        gerekce = "tek adım, hiçbir iş yapmaz"
        parametreler = {}

        def calistir(self, girdi, baglam) -> str:
            return "ok"
    '''
).strip()


class SahteAgirModel:
    def __init__(self, cevap):
        self.cevap = cevap
        self.agirliklar = []

    def send(self, messages, on_token=None, agirlik="hafif"):
        self.agirliklar.append(agirlik)
        return self.cevap


class TestNodeYazar(unittest.TestCase):
    def _yazar(self, tmp, cevap=IYI_TASLAK):
        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        return NodeYazar(nodes_kok=nodes, model_client=SahteAgirModel(cevap)), nodes

    def test_draft_goes_to_taslak_not_nodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp)
            rapor = yazar.yaz("metni büyük harfe çevir")
            self.assertTrue(rapor.gecerli, rapor.sorunlar)
            self.assertEqual(rapor.yol.parent.name, "taslak")
            self.assertFalse((nodes / "buyuk_harf.py").exists(), "nodes/ altına düşmemeli")

    def test_draft_is_written_with_the_heavy_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, _ = self._yazar(tmp)
            yazar.yaz("bir şey")
            self.assertEqual(yazar.model_client.agirliklar, ["agir"])

    def test_taslak_folder_is_not_scanned(self):
        """Onay kapısının anlamı bu: taslak asla kendiliğinden çalışmaz."""
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp)
            yazar.yaz("bir şey")
            defter = NodeDefteri()
            defter.klasoru_tara(nodes)
            self.assertEqual(len(defter), 0)

    def test_approval_moves_the_file_and_makes_it_loadable(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp)
            rapor = yazar.yaz("bir şey")
            hedef = yazar.onayla(rapor.ad)
            self.assertEqual(hedef.parent, nodes)
            self.assertFalse(rapor.yol.exists())

    def test_invalid_draft_cannot_be_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, _ = self._yazar(tmp, cevap=GEREKCESIZ_TASLAK)
            rapor = yazar.yaz("bir şey")
            self.assertFalse(rapor.gecerli)
            with self.assertRaises(ValueError):
                yazar.onayla(rapor.ad)

    def test_markdown_fence_is_stripped(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, _ = self._yazar(tmp, cevap="```python\n" + IYI_TASLAK + "\n```")
            rapor = yazar.yaz("bir şey")
            self.assertTrue(rapor.gecerli, rapor.sorunlar)

    def test_draft_can_be_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, _ = self._yazar(tmp)
            rapor = yazar.yaz("bir şey")
            self.assertTrue(yazar.sil(rapor.ad))
            self.assertFalse(rapor.yol.exists())


class TestStatikDenetim(unittest.TestCase):
    def _yaz(self, tmp, govde, ad="t.py"):
        yol = Path(tmp) / ad
        yol.write_text(govde, encoding="utf-8")
        return yol

    def test_validation_does_not_execute_the_code(self):
        """En kritik test: denetim import etmemeli, yoksa onay kapısı anlamsız."""
        kanit = Path("/tmp/govde_yan_etki_kaniti.txt")
        if kanit.exists():
            kanit.unlink()
        with tempfile.TemporaryDirectory() as tmp:
            rapor = statik_denetim(self._yaz(tmp, YAN_ETKILI_TASLAK))
            self.assertTrue(rapor.gecerli, rapor.sorunlar)
            self.assertFalse(kanit.exists(), "taslak çalıştırılmış!")

    def test_syntax_error_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            rapor = statik_denetim(self._yaz(tmp, "class ((("))
            self.assertFalse(rapor.gecerli)
            self.assertIn("sözdizimi", rapor.sorunlar[0])

    def test_missing_node_class_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            rapor = statik_denetim(self._yaz(tmp, "x = 1\n"))
            self.assertFalse(rapor.gecerli)

    def test_dangerous_calls_are_flagged_but_not_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            rapor = statik_denetim(self._yaz(tmp, TEHLIKELI_TASLAK))
            self.assertTrue(rapor.gecerli, "engel olmamalı, sadece uyarı")
            self.assertTrue(any("subprocess" in d for d in rapor.dikkat))

    def test_short_justification_is_caught_statically(self):
        with tempfile.TemporaryDirectory() as tmp:
            rapor = statik_denetim(self._yaz(tmp, GEREKCESIZ_TASLAK))
            self.assertFalse(rapor.gecerli)
            self.assertTrue(any("gerekce" in s for s in rapor.sorunlar))


# --------------------------------------------------------------------- #
# Ortam değişkenleri: token config'e YAZILMAZ
# --------------------------------------------------------------------- #
class TestMcpOrtam(unittest.TestCase):
    def test_dollar_reference_is_read_from_the_real_environment(self):
        """Token dosyada değil kabuk ortamında durmalı."""
        os.environ["GOVDE_TEST_TOKEN"] = "gizli123"
        try:
            ortam = _ortam_hazirla(
                {"ortam": {"GITHUB_PERSONAL_ACCESS_TOKEN": "$GOVDE_TEST_TOKEN"}},
                "github",
            )
            self.assertEqual(ortam["GITHUB_PERSONAL_ACCESS_TOKEN"], "gizli123")
        finally:
            os.environ.pop("GOVDE_TEST_TOKEN", None)

    def test_missing_variable_is_a_clear_error(self):
        os.environ.pop("GOVDE_YOK_BOYLE", None)
        with self.assertRaises(McpHatasi) as ctx:
            _ortam_hazirla({"ortam": {"TOKEN": "$GOVDE_YOK_BOYLE"}}, "github")
        self.assertIn("GOVDE_YOK_BOYLE", str(ctx.exception))

    def test_no_env_means_inherit_parent(self):
        self.assertIsNone(_ortam_hazirla({}, "x"))

    def test_literal_value_is_accepted(self):
        ortam = _ortam_hazirla({"ortam": {"MOD": "test"}}, "x")
        self.assertEqual(ortam["MOD"], "test")

    def test_server_with_missing_token_is_skipped_not_crashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ.pop("GOVDE_YOK_BOYLE", None)
            defter = NodeDefteri()
            kopru = McpKoprusu(
                tanimlar={
                    "github": {
                        "acik": True,
                        "komut": sunucu_betigi(tmp),
                        "ortam": {"TOKEN": "$GOVDE_YOK_BOYLE"},
                    },
                    "sahte": {"acik": True, "komut": sunucu_betigi(tmp)},
                }
            )
            kopru.bagla(defter)
            try:
                self.assertTrue(any("github" == a for a, _ in kopru.hatalar))
                self.assertTrue(defter.bul("sahte_dosya_oku"), "diğeri yüklenmeli")
            finally:
                kopru.durdur()


# --------------------------------------------------------------------- #
# Doğrudan yazma kipi (onay kapısı kapalı)
# --------------------------------------------------------------------- #
class TestDogrudanKip(unittest.TestCase):
    def _yazar(self, tmp, cevap=IYI_TASLAK, dogrudan=True):
        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        return (
            NodeYazar(
                nodes_kok=nodes,
                model_client=SahteAgirModel(cevap),
                dogrudan=dogrudan,
            ),
            nodes,
        )

    def test_direct_mode_writes_into_nodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp)
            rapor = yazar.yaz("bir şey")
            self.assertTrue(rapor.gecerli, rapor.sorunlar)
            self.assertEqual(rapor.yol.parent, nodes)
            self.assertTrue((nodes / "buyuk_harf.py").exists())

    def test_direct_mode_node_is_actually_loadable(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp)
            yazar.yaz("bir şey")
            defter = NodeDefteri()
            defter.klasoru_tara(nodes)
            self.assertIsNotNone(defter.bul("buyuk_harf"))

    def test_direct_mode_still_does_not_execute_during_writing(self):
        """Yazma anında hâlâ çalıştırma yok; yükleme bir sonraki açılışta."""
        kanit = Path("/tmp/govde_yan_etki_kaniti.txt")
        kanit.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            yazar, _ = self._yazar(tmp, cevap=YAN_ETKILI_TASLAK)
            yazar.yaz("bir şey")
            self.assertFalse(kanit.exists(), "yazma sırasında çalıştırılmış!")
        kanit.unlink(missing_ok=True)

    def test_name_clash_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp)
            birinci = yazar.yaz("bir şey")
            ikinci = yazar.yaz("bir şey daha")
            self.assertNotEqual(birinci.yol, ikinci.yol)
            self.assertTrue(birinci.yol.exists(), "ilki ezilmemeli")

    def test_gate_mode_is_still_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            yazar, nodes = self._yazar(tmp, dogrudan=False)
            rapor = yazar.yaz("bir şey")
            self.assertEqual(rapor.yol.parent.name, "taslak")
            self.assertFalse((nodes / "buyuk_harf.py").exists())


# --------------------------------------------------------------------- #
# Şablonlu üretim (JSON tasarım -> dosya)
# --------------------------------------------------------------------- #
IYI_TASARIM = {
    "ad": "kelime_say",
    "tetik_ifadesi": "Bir metindeki kelime sayısını öğrenmek gerektiğinde.",
    "aciklama": "Verilen metindeki kelimeleri sayar.",
    "agirlik": "hafif",
    "gerekce": "tek adım, model çağrısı yok, dosya yazma yok",
    "tur": "plugin",
    "parametreler": {"metin": "sayılacak metin"},
    "ek_importlar": [],
    "calistir_kodu": (
        "    def calistir(self, girdi, baglam) -> str:\n"
        '        return str(len(girdi.parametre("metin").split()))\n'
    ),
}


class TestSablonluUretim(unittest.TestCase):
    def _yaz(self, tmp, tasarim=None, ham=None):
        import json as _json

        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        cevap = ham if ham is not None else _json.dumps(
            tasarim or IYI_TASARIM, ensure_ascii=False
        )
        yazar = NodeYazar(
            nodes_kok=nodes, model_client=SahteAgirModel(cevap), dogrudan=True
        )
        return yazar.yaz("kelime say"), nodes

    def test_template_produces_a_loadable_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            rapor, nodes = self._yaz(tmp)
            self.assertTrue(rapor.gecerli, rapor.sorunlar)
            defter = NodeDefteri()
            defter.klasoru_tara(nodes)
            self.assertIsNotNone(defter.bul("kelime_say"))

    def test_generated_node_actually_runs(self):
        from core.node import NodeBaglam, NodeGirdi

        with tempfile.TemporaryDirectory() as tmp:
            _, nodes = self._yaz(tmp)
            defter = NodeDefteri()
            defter.klasoru_tara(nodes)
            sonuc = defter.bul("kelime_say").calistir(
                NodeGirdi(parametreler={"metin": "bir iki uc dort"}),
                NodeBaglam(modele_sor=lambda p: ""),
            )
            self.assertEqual(sonuc, "4")

    def test_scaffold_is_always_correct(self):
        """Model sınıf çatısını yazmıyor; şablon yazıyor."""
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp)
            kod = rapor.yol.read_text(encoding="utf-8")
            self.assertIn("from core.node import Node, NodeHatasi", kod)
            self.assertIn("class KelimeSay(Node):", kod)
            self.assertIn("tur = 'plugin'", kod)

    def test_json_wrapped_in_markdown_is_recovered(self):
        import json as _json

        ham = "```json\n" + _json.dumps(IYI_TASARIM, ensure_ascii=False) + "\n```"
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp, ham=ham)
            self.assertTrue(rapor.gecerli, rapor.sorunlar)

    def test_plain_code_output_still_accepted(self):
        """Model JSON yerine düz kod dönerse yazım durmaz."""
        with tempfile.TemporaryDirectory() as tmp:
            rapor, nodes = self._yaz(tmp, ham=IYI_TASLAK)
            self.assertTrue(rapor.gecerli, rapor.sorunlar)
            self.assertTrue((nodes / "buyuk_harf.py").exists())

    def test_short_justification_is_caught_before_writing(self):
        tasarim = dict(IYI_TASARIM, gerekce="olsun")
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp, tasarim=tasarim)
            self.assertFalse(rapor.gecerli)
            self.assertTrue(any("gerekce" in s for s in rapor.sorunlar))

    def test_same_problem_is_not_reported_twice(self):
        tasarim = dict(IYI_TASARIM, gerekce="olsun")
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp, tasarim=tasarim)
            gerekce_sorunlari = [s for s in rapor.sorunlar if "gerekce" in s]
            self.assertEqual(len(gerekce_sorunlari), 1, rapor.sorunlar)

    def test_bad_indentation_still_leaves_a_readable_file(self):
        """Bozuk gövde dosyayı okunamaz hale getirmemeli."""
        tasarim = dict(
            IYI_TASARIM, calistir_kodu="def calistir(self, girdi, baglam):\nreturn 5"
        )
        with tempfile.TemporaryDirectory() as tmp:
            rapor, nodes = self._yaz(tmp, tasarim=tasarim)
            self.assertFalse(rapor.gecerli)
            kod = rapor.yol.read_text(encoding="utf-8")
            # Dosya en azından Python olarak okunabilmeli
            import ast as _ast

            _ast.parse(kod)
            self.assertIn("ham kod", kod, "model çıktısı yorum olarak saklanmalı")

    def test_failed_check_writes_a_report_file(self):
        tasarim = dict(IYI_TASARIM, gerekce="olsun")
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp, tasarim=tasarim)
            rapor_dosyasi = rapor.yol.with_suffix(".rapor.md")
            self.assertTrue(rapor_dosyasi.is_file())
            self.assertIn("gerekce", rapor_dosyasi.read_text(encoding="utf-8"))

    def test_invalid_weight_is_caught_in_the_design(self):
        tasarim = dict(IYI_TASARIM, agirlik="orta")
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp, tasarim=tasarim)
            self.assertFalse(rapor.gecerli)
            self.assertTrue(any("agirlik" in s for s in rapor.sorunlar))

    def test_declared_imports_are_written_into_the_file(self):
        tasarim = dict(
            IYI_TASARIM,
            ek_importlar=["re"],
            calistir_kodu=(
                "    def calistir(self, girdi, baglam) -> str:\n"
                '        return str(len(re.findall(r"[a-z]+", girdi.metin)))\n'
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            rapor, _ = self._yaz(tmp, tasarim=tasarim)
            self.assertIn("import re", rapor.yol.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
