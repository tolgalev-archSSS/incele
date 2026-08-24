"""
Node paket sistemi testleri — paketleme, kurulum, kaldırma.

Hiçbir Node import edilmez: kurulum yalnızca doğrulama + taşımadır.
"""

import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_paket import (  # noqa: E402
    KUNYE_ADI,
    KURALLAR_ADI,
    NodePaketleyici,
    PaketHatasi,
)

IYI_NODE = textwrap.dedent(
    '''
    from core.node import Node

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

BOZUK_NODE = IYI_NODE.replace('gerekce = "tek satır dönüşüm, dosya yok"', 'gerekce = "olsun"')

YAN_ETKILI_NODE = textwrap.dedent(
    '''
    from core.node import Node
    from pathlib import Path

    Path("/tmp/govde_paket_kaniti.txt").write_text("calistim", encoding="utf-8")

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


class PaketTestTemeli(unittest.TestCase):
    def kur(self, tmp, kurallar=True):
        gelen = Path(tmp) / "nodes"
        kurulu = Path(tmp) / "nodes_kurulu"
        gelen.mkdir()
        kurallar_yolu = None
        if kurallar:
            kurallar_yolu = Path(tmp) / "NODE_YAZMA.md"
            kurallar_yolu.write_text(
                "# Node Yazma Kılavuzu\n\nkurallar burada", encoding="utf-8"
            )
        pk = NodePaketleyici(
            gelen_kutusu=gelen, kurulu_dizin=kurulu, kurallar_yolu=kurallar_yolu
        )
        return pk, gelen, kurulu

    def gelene_koy(self, gelen: Path, ad: str, icerik: str) -> Path:
        yol = gelen / f"{ad}.py"
        yol.write_text(icerik, encoding="utf-8")
        return yol


# --------------------------------------------------------------------- #
# Gelen kutusu / kurulu ayrımı
# --------------------------------------------------------------------- #
class TestKurulum(PaketTestTemeli):
    def test_install_moves_from_inbox_to_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            kaynak = self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)

            sonuc = pk.yukle("buyuk_harf")

            self.assertEqual(sonuc.hedef, kurulu / "buyuk_harf.py")
            self.assertTrue(sonuc.hedef.is_file())
            self.assertFalse(kaynak.exists(), "gelen kutusundan taşınmalıydı")

    def test_installed_node_gets_a_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            pk.yukle("buyuk_harf")

            self.assertTrue((kurulu / "buyuk_harf.yaml").is_file())
            kunye = pk.kurulular()[0]
            self.assertEqual(kunye.ad, "buyuk_harf")
            self.assertEqual(kunye.agirlik, "hafif")
            self.assertIn("Node Yazma Kılavuzu", kunye.kurallar)

    def test_invalid_node_is_not_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            kaynak = self.gelene_koy(gelen, "bozuk", BOZUK_NODE)

            with self.assertRaises(PaketHatasi):
                pk.yukle("bozuk")

            self.assertTrue(kaynak.exists(), "geçersiz Node taşınmamalı")
            self.assertFalse((kurulu / "bozuk.py").exists())

    def test_install_does_not_execute_the_code(self):
        """Kurulum doğrulama + taşımadır; kod ancak açılışta yüklenir."""
        kanit = Path("/tmp/govde_paket_kaniti.txt")
        kanit.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp)
            self.gelene_koy(gelen, "yan_etkili", YAN_ETKILI_NODE)
            pk.yukle("yan_etkili")
            self.assertFalse(kanit.exists(), "kurulum sırasında kod çalıştı!")
        kanit.unlink(missing_ok=True)

    def test_installing_twice_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            pk.yukle("buyuk_harf")
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            with self.assertRaises(PaketHatasi) as ctx:
                pk.yukle("buyuk_harf")
            self.assertIn("zaten kurulu", str(ctx.exception))

    def test_uninstall_returns_it_to_the_inbox_without_deleting(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            pk.yukle("buyuk_harf")

            self.assertTrue(pk.kaldir("buyuk_harf"))
            self.assertFalse((kurulu / "buyuk_harf.py").exists())
            self.assertFalse((kurulu / "buyuk_harf.yaml").exists())
            self.assertTrue((gelen / "buyuk_harf.py").is_file(), "silinmemeli")

    def test_uninstalling_unknown_node_is_false_not_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, _ = self.kur(tmp)
            self.assertFalse(pk.kaldir("yok_boyle"))


# --------------------------------------------------------------------- #
# Paketleme
# --------------------------------------------------------------------- #
class TestPaketleme(PaketTestTemeli):
    def test_package_contains_code_manifest_and_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            zip_yolu = pk.paketle("buyuk_harf", hedef_dizin=Path(tmp))

            with zipfile.ZipFile(zip_yolu) as zf:
                adlar = set(zf.namelist())
            self.assertIn("buyuk_harf.py", adlar)
            self.assertIn(KUNYE_ADI, adlar)
            self.assertIn(KURALLAR_ADI, adlar)

    def test_package_without_rules_file_still_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp, kurallar=False)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            zip_yolu = pk.paketle("buyuk_harf", hedef_dizin=Path(tmp))
            with zipfile.ZipFile(zip_yolu) as zf:
                self.assertNotIn(KURALLAR_ADI, zf.namelist())

    def test_packaging_unknown_node_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, _ = self.kur(tmp)
            with self.assertRaises(PaketHatasi):
                pk.paketle("yok_boyle")


# --------------------------------------------------------------------- #
# Zip'ten kurulum
# --------------------------------------------------------------------- #
class TestZiptenKurulum(PaketTestTemeli):
    def test_round_trip_package_then_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            zip_yolu = pk.paketle("buyuk_harf", hedef_dizin=Path(tmp) / "dagitim")
            pk.kaldir("buyuk_harf")
            (gelen / "buyuk_harf.py").unlink(missing_ok=True)

            sonuc = pk.yukle(str(zip_yolu))
            self.assertEqual(sonuc.hedef, kurulu / "buyuk_harf.py")
            self.assertIn("BuyukHarf", sonuc.hedef.read_text(encoding="utf-8"))

    def test_installed_from_zip_is_loadable_by_the_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            zip_yolu = pk.paketle("buyuk_harf", hedef_dizin=Path(tmp) / "dagitim")
            pk.kaldir("buyuk_harf")
            (gelen / "buyuk_harf.py").unlink(missing_ok=True)
            pk.yukle(str(zip_yolu))

            defter = NodeDefteri()
            defter.klasoru_tara(kurulu)
            self.assertIsNotNone(defter.bul("buyuk_harf"))

    def test_packages_own_rules_are_kept_alongside(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", IYI_NODE)
            zip_yolu = pk.paketle("buyuk_harf", hedef_dizin=Path(tmp) / "dagitim")
            pk.kaldir("buyuk_harf")
            (gelen / "buyuk_harf.py").unlink(missing_ok=True)
            pk.yukle(str(zip_yolu))

            self.assertTrue((kurulu / "buyuk_harf_KURALLAR.md").is_file())

    def test_path_traversal_in_zip_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, kurulu = self.kur(tmp)
            kotu = Path(tmp) / "kotu.zip"
            with zipfile.ZipFile(kotu, "w") as zf:
                zf.writestr("../../kacti.py", IYI_NODE)
            with self.assertRaises(PaketHatasi) as ctx:
                pk.yukle(str(kotu))
            self.assertIn("güvensiz", str(ctx.exception))
            self.assertFalse((Path(tmp).parent / "kacti.py").exists())

    def test_zip_with_two_nodes_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, _ = self.kur(tmp)
            coklu = Path(tmp) / "coklu.zip"
            with zipfile.ZipFile(coklu, "w") as zf:
                zf.writestr("a.py", IYI_NODE)
                zf.writestr("b.py", IYI_NODE)
            with self.assertRaises(PaketHatasi) as ctx:
                pk.yukle(str(coklu))
            self.assertIn("birden fazla", str(ctx.exception))

    def test_broken_zip_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, _ = self.kur(tmp)
            bozuk = Path(tmp) / "bozuk.zip"
            bozuk.write_text("bu zip degil", encoding="utf-8")
            with self.assertRaises(PaketHatasi):
                pk.yukle(str(bozuk))

    def test_zip_install_does_not_execute_the_code(self):
        kanit = Path("/tmp/govde_paket_kaniti.txt")
        kanit.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, _ = self.kur(tmp)
            paket = Path(tmp) / "yan.zip"
            with zipfile.ZipFile(paket, "w") as zf:
                zf.writestr("yan_etkili.py", YAN_ETKILI_NODE)
            pk.yukle(str(paket))
            self.assertFalse(kanit.exists(), "zip kurulumunda kod çalıştı!")
        kanit.unlink(missing_ok=True)

    def test_no_temp_leftovers_after_zip_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp)
            paket = Path(tmp) / "p.zip"
            with zipfile.ZipFile(paket, "w") as zf:
                zf.writestr("buyuk_harf.py", IYI_NODE)
            pk.yukle(str(paket))
            self.assertEqual(list(gelen.glob("_acilan_*")), [])


# --------------------------------------------------------------------- #
# Listeleme
# --------------------------------------------------------------------- #
class TestListeleme(PaketTestTemeli):
    def test_inbox_lists_py_and_zip_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp)
            self.gelene_koy(gelen, "a", IYI_NODE)
            (gelen / "b.zip").write_bytes(b"x")
            (gelen / "__init__.py").write_text("", encoding="utf-8")
            (gelen / "notlar.txt").write_text("", encoding="utf-8")

            adlar = {p.name for p in pk.gelenler()}
            self.assertEqual(adlar, {"a.py", "b.zip"})


# --------------------------------------------------------------------- #
# B-03 · Zip bombası koruması
# --------------------------------------------------------------------- #
class TestPaketBoyutu(PaketTestTemeli):
    def _zip_yaz(self, tmp, ad, ek_veri="", girdi_sayisi=1):
        yol = Path(tmp) / f"{ad}.zip"
        with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{ad}.py", IYI_NODE.replace('"buyuk_harf"', f'"{ad}"') + ek_veri)
            for i in range(girdi_sayisi - 1):
                zf.writestr(f"dolgu_{i}.txt", "x")
        return yol

    def test_zip_bomb_is_refused(self):
        """60 KB'lık zip 60 MB'a açılmamalı."""
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, kurulu = self.kur(tmp)
            bomba = self._zip_yaz(tmp, "bomba", "\n# " + "A" * (60 * 1024 * 1024))
            self.assertLess(bomba.stat().st_size, 1024 * 1024, "zip küçük olmalı")
            with self.assertRaises(PaketHatasi) as ctx:
                pk.yukle(str(bomba))
            self.assertIn("sınır", str(ctx.exception))
            self.assertFalse((kurulu / "bomba.py").exists())

    def test_too_many_entries_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, _ = self.kur(tmp)
            paket = self._zip_yaz(tmp, "kalabalik", girdi_sayisi=80)
            with self.assertRaises(PaketHatasi) as ctx:
                pk.yukle(str(paket))
            self.assertIn("girdi", str(ctx.exception))

    def test_normal_package_still_installs(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, _, kurulu = self.kur(tmp)
            paket = self._zip_yaz(tmp, "buyuk_harf")
            pk.yukle(str(paket))
            self.assertTrue((kurulu / "buyuk_harf.py").is_file())


# --------------------------------------------------------------------- #
# B-11 · Sürüm yükseltme
# --------------------------------------------------------------------- #
class TestSurumYukseltme(PaketTestTemeli):
    def _kod(self, not_metni):
        return IYI_NODE.replace(
            'aciklama = "Verilen metni büyük harfe çevirir."',
            f'aciklama = "{not_metni}"',
        )

    def test_second_install_without_flag_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, _ = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", self._kod("SÜRÜM 1"))
            pk.yukle("buyuk_harf")
            self.gelene_koy(gelen, "buyuk_harf", self._kod("SÜRÜM 2"))
            with self.assertRaises(PaketHatasi):
                pk.yukle("buyuk_harf")

    def test_upgrade_replaces_and_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", self._kod("SÜRÜM 1"))
            pk.yukle("buyuk_harf")
            self.gelene_koy(gelen, "buyuk_harf", self._kod("SÜRÜM 2"))
            pk.yukle("buyuk_harf", guncelle=True)

            self.assertIn("SÜRÜM 2", pk.kurulular()[0].aciklama)
            arsiv = list((kurulu / "arsiv").glob("*.py"))
            self.assertEqual(len(arsiv), 1)
            self.assertIn("SÜRÜM 1", arsiv[0].read_text(encoding="utf-8"))

    def test_upgrade_from_a_zip_also_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", self._kod("SÜRÜM 1"))
            pk.yukle("buyuk_harf")

            paket = Path(tmp) / "yeni.zip"
            with zipfile.ZipFile(paket, "w") as zf:
                zf.writestr("buyuk_harf.py", self._kod("SÜRÜM 2"))
            pk.yukle(str(paket), guncelle=True)

            self.assertIn("SÜRÜM 2", (kurulu / "buyuk_harf.py").read_text(encoding="utf-8"))
            self.assertTrue(list((kurulu / "arsiv").glob("*.py")))

    def test_upgrading_something_not_installed_just_installs(self):
        with tempfile.TemporaryDirectory() as tmp:
            pk, gelen, kurulu = self.kur(tmp)
            self.gelene_koy(gelen, "buyuk_harf", self._kod("İLK"))
            pk.yukle("buyuk_harf", guncelle=True)
            self.assertTrue((kurulu / "buyuk_harf.py").is_file())


if __name__ == "__main__":
    unittest.main()
