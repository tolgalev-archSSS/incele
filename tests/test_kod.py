"""
Kod yazma katmanı testleri.

Gerçek model çağrılmaz; "model" bir fonksiyondur ve ne döndüreceğini
test belirler. Aider testleri gerçek aider yerine SAHTE bir aider
betiğine karşı çalışır — böylece sarmalayıcının argüman kurgusu, hata
yolu ve zaman aşımı gerçekten sınanır.

Dosya sistemi ve git gerçektir (geçici depo).
"""

import os
import stat
import time
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.kod_alani import KIP_CIKTI, KIP_YERINDE, KodAlani, KodAlaniHatasi  # noqa: E402
from core.kod_hizmeti import KodHizmeti  # noqa: E402
from core.kodlayicilar import KodIstegi  # noqa: E402
from core.kodlayicilar.ici import IciKodlayici  # noqa: E402
from core.node import NodeHatasi  # noqa: E402

GIT_VAR = subprocess.run(
    ["git", "--version"], capture_output=True
).returncode == 0


def depo_kur(tmp, dosyalar=None, git=True):
    kok = Path(tmp) / "proje"
    kok.mkdir()
    for ad, icerik in (dosyalar or {}).items():
        (kok / ad).write_text(icerik, encoding="utf-8")
    if git and GIT_VAR:
        for komut in (
            ["init", "-q"],
            ["config", "user.email", "t@t"],
            ["config", "user.name", "t"],
            ["add", "-A"],
            ["commit", "-q", "-m", "ilk"],
        ):
            subprocess.run(["git", "-C", str(kok), *komut], capture_output=True)
    return kok


# --------------------------------------------------------------------- #
# Yazma izninin sınırı
# --------------------------------------------------------------------- #
class TestKodAlani(unittest.TestCase):
    """Bu sınıf 'yerinde' kipi sınar; çıktı kipi TestCiktiKipi'nde."""

    def test_writing_outside_the_root_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"}, git=False)
            alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=False)
            disari = Path(tmp) / "kacti.txt"
            for yol in ["../kacti.txt", str(disari), "../../etc/passwd"]:
                with self.assertRaises(KodAlaniHatasi, msg=yol):
                    alan.yaz(yol, "zarar")
            self.assertFalse(disari.exists())

    def test_symlink_escape_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {}, git=False)
            disari = Path(tmp) / "disari"
            disari.mkdir()
            try:
                (kok / "kapi").symlink_to(disari)
            except OSError:
                self.skipTest("sembolik bağ oluşturulamadı")
            alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=False)
            with self.assertRaises(KodAlaniHatasi):
                alan.yaz("kapi/x.txt", "zarar")

    def test_writing_inside_the_root_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {}, git=False)
            alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=False)
            alan.yaz("alt/dizin/a.py", "x = 1\n")
            self.assertEqual((kok / "alt/dizin/a.py").read_text(), "x = 1\n")

    def test_oversized_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {}, git=False)
            alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=False, azami_dosya_boyutu=10)
            with self.assertRaises(KodAlaniHatasi):
                alan.yaz("a.py", "x" * 100)

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_dirty_worktree_blocks_the_job(self):
        """Kullanıcının commit'lenmemiş işi asla riske atılmaz."""
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"})
            (kok / "a.py").write_text("elle degistirdim\n", encoding="utf-8")
            alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=True)
            with self.assertRaises(KodAlaniHatasi) as ctx:
                alan.hazirla()
            self.assertIn("commit", str(ctx.exception).lower())

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_non_git_directory_is_refused_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x\n"}, git=False)
            with self.assertRaises(KodAlaniHatasi) as ctx:
                KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=True).hazirla()
            self.assertIn("git", str(ctx.exception).lower())

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_clean_repo_is_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            alan = KodAlani(kok=depo_kur(tmp, {"a.py": "x\n"}), kip=KIP_YERINDE, git_zorunlu=True)
            alan.hazirla()  # hata fırlatmamalı


# --------------------------------------------------------------------- #
# İç kodlayıcı
# --------------------------------------------------------------------- #
def blok(dosya, ara, yeni):
    return f"DOSYA: {dosya}\n<<<<<<< ARA\n{ara}\n=======\n{yeni}\n>>>>>>> DEGISTIR"


class TestIciKodlayici(unittest.TestCase):
    def _istek(self, kok, dosyalar, cevaplar):
        kutu = list(cevaplar)
        alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=False)
        return KodIstegi(
            istek="değiştir",
            dosyalar=dosyalar,
            alan=alan,
            modele_sor=lambda p: kutu.pop(0) if kutu else "",
        ), alan

    def test_search_replace_block_is_applied(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "def f():\n    return 1\n"}, git=False)
            istek, _ = self._istek(
                kok, ["a.py"], [blok("a.py", "    return 1", "    return 2")]
            )
            sonuc = IciKodlayici().duzenle(istek)
            self.assertEqual(sonuc.degisen, ["a.py"])
            self.assertIn("return 2", (kok / "a.py").read_text())

    def test_ambiguous_search_is_rejected_then_retried(self):
        """ARA metni iki kez geçiyorsa uygulanmaz; model uyarılıp yeniden sorulur."""
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\nx = 1\n"}, git=False)
            istek, _ = self._istek(
                kok,
                ["a.py"],
                [
                    blok("a.py", "x = 1", "x = 2"),          # belirsiz
                    blok("a.py", "x = 1\nx = 1", "x = 2\n"),  # benzersiz
                ],
            )
            sonuc = IciKodlayici().duzenle(istek)
            self.assertEqual(sonuc.degisen, ["a.py"])

    def test_nothing_is_written_if_any_block_fails(self):
        """Hepsi ya uygulanır ya hiçbiri: yarım düzenlenmiş dosya kalmaz."""
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "a = 1\n", "b.py": "b = 1\n"}, git=False)
            kotu = (
                blok("a.py", "a = 1", "a = 2")
                + "\n"
                + blok("b.py", "BULUNMAYAN", "x")
            )
            istek, _ = self._istek(kok, ["a.py", "b.py"], [kotu, kotu])
            with self.assertRaises(NodeHatasi):
                IciKodlayici().duzenle(istek)
            self.assertEqual((kok / "a.py").read_text(), "a = 1\n", "a.py bozulmamalı")

    def test_falls_back_to_whole_file_for_single_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"}, git=False)
            istek, _ = self._istek(
                kok,
                ["a.py"],
                ["blok üretemedim", "yine üretemedim", "```python\nx = 42\n```"],
            )
            sonuc = IciKodlayici().duzenle(istek)
            self.assertEqual(sonuc.degisen, ["a.py"])
            self.assertEqual((kok / "a.py").read_text(), "x = 42\n")

    def test_empty_whole_file_response_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"}, git=False)
            istek, _ = self._istek(kok, ["a.py"], ["yok", "yok", "   "])
            with self.assertRaises(NodeHatasi):
                IciKodlayici().duzenle(istek)
            self.assertEqual((kok / "a.py").read_text(), "x = 1\n")

    def test_block_referring_to_unlisted_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n", "gizli.py": "s = 1\n"}, git=False)
            kotu = blok("gizli.py", "s = 1", "s = 2")
            istek, _ = self._istek(kok, ["a.py"], [kotu, kotu, "x = 1\n"])
            IciKodlayici().duzenle(istek)
            self.assertEqual((kok / "gizli.py").read_text(), "s = 1\n")


# --------------------------------------------------------------------- #
# Kod hizmeti: commit ve geri alma
# --------------------------------------------------------------------- #
class TestKodHizmeti(unittest.TestCase):
    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_change_is_committed_and_revertable(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"})
            hizmet = KodHizmeti(
                alan=KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=True),
                kodlayici_adi="ici",
            )
            sonuc = hizmet.duzenle(
                istek="x'i 2 yap",
                dosyalar=["a.py"],
                modele_sor=lambda p: blok("a.py", "x = 1", "x = 2"),
            )
            self.assertEqual(sonuc.degisen, ["a.py"])
            self.assertTrue(sonuc.commit, "commit atılmalıydı")
            self.assertIn("x = 2", (kok / "a.py").read_text())

            subprocess.run(
                ["git", "-C", str(kok), "revert", "--no-edit", sonuc.commit],
                capture_output=True,
            )
            self.assertIn("x = 1", (kok / "a.py").read_text(), "geri alma çalışmalı")

    def test_missing_directory_is_a_clear_error(self):
        hizmet = KodHizmeti(alan=None)
        with self.assertRaises(RuntimeError):
            hizmet.duzenle(istek="x", dosyalar=["a.py"], modele_sor=lambda p: "")


# --------------------------------------------------------------------- #
# Aider sarmalayıcısı — sahte aider betiğine karşı
# --------------------------------------------------------------------- #
SAHTE_AIDER = """#!/usr/bin/env python3
import sys, pathlib
# Argümanları kaydet, --file ile verilen dosyaya bir satır ekle.
pathlib.Path("aider_argv.txt").write_text(" ".join(sys.argv[1:]), encoding="utf-8")
dosyalar = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--file"]
for d in dosyalar:
    p = pathlib.Path(d)
    p.write_text(p.read_text(encoding="utf-8") + "# aider dokundu\\n", encoding="utf-8")
print("aider bitti")
"""

PATLAYAN_AIDER = """#!/usr/bin/env python3
import sys
print("bir seyler ters gitti", file=sys.stderr)
sys.exit(1)
"""


class TestAiderKodlayici(unittest.TestCase):
    def _sahte_aider(self, tmp, govde=SAHTE_AIDER):
        kutu = Path(tmp) / "kutu"
        kutu.mkdir()
        yol = kutu / "aider"
        yol.write_text(govde, encoding="utf-8")
        yol.chmod(yol.stat().st_mode | stat.S_IEXEC)
        return kutu

    def _calistir(self, kok, kutu, sadece_kutu=False):
        """
        sadece_kutu=True ise PATH tamamen kutuyla değiştirilir.

        Eskiden kutu PATH'in BAŞINA ekleniyordu; "aider kurulu değil"
        testi bu yüzden yalnızca aider'ın kurulu OLMADIĞI makinelerde
        geçiyordu. Ortama bağlı geçen test, yanlış güven verir.
        """
        from core.kodlayicilar.aider import AiderKodlayici

        alan = KodAlani(kok=kok, kip=KIP_YERINDE, git_zorunlu=False)
        istek = KodIstegi(
            istek="bir satır ekle",
            dosyalar=["a.py"],
            alan=alan,
            modele_sor=lambda p: "",
        )
        istek.model = "qwen2.5-coder:14b"
        istek.ollama_host = "http://127.0.0.1:11434"
        eski_path = os.environ.get("PATH", "")
        os.environ["PATH"] = (
            str(kutu) if sadece_kutu else f"{kutu}{os.pathsep}{eski_path}"
        )
        try:
            return AiderKodlayici().duzenle(istek)
        finally:
            os.environ["PATH"] = eski_path

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_aider_is_called_one_shot_and_changes_are_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"})
            sonuc = self._calistir(kok, self._sahte_aider(tmp))
            self.assertIn("a.py", " ".join(sonuc.degisen))
            self.assertIn("aider dokundu", (kok / "a.py").read_text())

            argv = (kok / "aider_argv.txt").read_text()
            # Etkileşimsiz, tek seferlik ve commit'i gövdeye bırakan çağrı
            for beklenen in ("--message", "--yes-always", "--no-auto-commits", "--file"):
                self.assertIn(beklenen, argv, beklenen)
            self.assertIn("ollama_chat/qwen2.5-coder:14b", argv)

    def test_missing_aider_gives_an_actionable_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x\n"}, git=False)
            bos = Path(tmp) / "bos"
            bos.mkdir()
            with self.assertRaises(NodeHatasi) as ctx:
                self._calistir(kok, bos, sadece_kutu=True)
            self.assertIn("aider", str(ctx.exception).lower())

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_aider_failure_is_reported_not_swallowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = depo_kur(tmp, {"a.py": "x = 1\n"})
            with self.assertRaises(NodeHatasi) as ctx:
                self._calistir(kok, self._sahte_aider(tmp, PATLAYAN_AIDER))
            self.assertIn("ters gitti", str(ctx.exception))


# --------------------------------------------------------------------- #
# Ollama bağlam kırpma tuzağı
# --------------------------------------------------------------------- #
class TestNumCtx(unittest.TestCase):
    def test_num_ctx_is_sent_to_the_engine(self):
        """Ollama bağlamı sessizce kırpar; num_ctx açıkça gönderilmeli."""
        from core.config import Config
        from core.saglayicilar.ollama import OllamaSaglayici

        cfg = Config()
        cfg.num_ctx = 16384
        payload = {"model": "x", "messages": [], "stream": False}
        OllamaSaglayici(cfg)._baglam_ayari(payload)
        self.assertEqual(payload["options"]["num_ctx"], 16384)

    def test_zero_means_engine_default(self):
        from core.config import Config
        from core.saglayicilar.ollama import OllamaSaglayici

        cfg = Config()
        cfg.num_ctx = 0
        payload = {}
        OllamaSaglayici(cfg)._baglam_ayari(payload)
        self.assertNotIn("options", payload)


# --------------------------------------------------------------------- #
# ÇIKTI KİPİ — varsayılan. Orijinale hiç dokunulmaz, git gerekmez.
# --------------------------------------------------------------------- #
def cikti_alani(tmp, kaynak, azami=400_000):
    cikti = Path(tmp) / "cikti"
    return KodAlani(
        kok=kaynak, kip=KIP_CIKTI, cikti_kok=cikti, azami_dosya_boyutu=azami
    ), cikti


class TestCiktiKipi(unittest.TestCase):
    def test_original_is_never_touched(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x = 1\n"}, git=False)
            alan, _ = cikti_alani(tmp, kaynak)
            alan.hazirla()
            alan.yaz("a.py", "x = 999\n")
            self.assertEqual((kaynak / "a.py").read_text(), "x = 1\n")

    def test_result_lands_in_a_timestamped_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {}, git=False)
            (kaynak / "alt").mkdir()
            (kaynak / "alt/b.py").write_text("y = 1\n", encoding="utf-8")
            alan, cikti = cikti_alani(tmp, kaynak)
            alan.hazirla()
            yazilan = alan.yaz("alt/b.py", "y = 2\n")
            self.assertTrue(str(yazilan).startswith(str(cikti.resolve())))
            self.assertTrue(str(yazilan).endswith("alt/b.py"), "ağaç korunmalı")
            self.assertEqual(yazilan.read_text(), "y = 2\n")

    def test_no_git_needed_in_output_mode(self):
        """git deposu olmayan bir klasörde bile çalışır."""
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x\n"}, git=False)
            alan, _ = cikti_alani(tmp, kaynak)
            alan.hazirla()  # hata fırlatmamalı
            self.assertIsNone(alan.commit_at("olmaz"), "çıktı kipinde commit yok")

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_dirty_worktree_does_not_block_output_mode(self):
        """Kirli çalışma alanı çıktı kipini engellemez — orijinale dokunulmuyor."""
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x = 1\n"})
            (kaynak / "a.py").write_text("elle degistirdim\n", encoding="utf-8")
            alan, _ = cikti_alani(tmp, kaynak)
            alan.hazirla()

    def test_output_inside_source_is_refused(self):
        """Yoksa üretilen dosyalar bir sonraki işte kaynak sanılırdı."""
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x\n"}, git=False)
            alan = KodAlani(kok=kaynak, kip=KIP_CIKTI, cikti_kok=kaynak / "cikti")
            with self.assertRaises(KodAlaniHatasi) as ctx:
                alan.hazirla()
            self.assertIn("içinde olmamalı", str(ctx.exception))

    def test_missing_output_dir_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x\n"}, git=False)
            alan = KodAlani(kok=kaynak, kip=KIP_CIKTI, cikti_kok=None)
            with self.assertRaises(KodAlaniHatasi) as ctx:
                alan.hazirla()
            self.assertIn("cikti", str(ctx.exception).lower())

    def test_reading_outside_source_still_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x\n"}, git=False)
            alan, _ = cikti_alani(tmp, kaynak)
            with self.assertRaises(KodAlaniHatasi):
                alan.oku("../../etc/passwd")

    def test_two_runs_do_not_overwrite_each_other(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x = 1\n"}, git=False)
            alan1, cikti = cikti_alani(tmp, kaynak)
            alan1.hazirla()
            alan1.yaz("a.py", "birinci\n")
            time.sleep(1.05)  # klasör adı saniye çözünürlüklü
            alan2 = KodAlani(kok=kaynak, kip=KIP_CIKTI, cikti_kok=cikti)
            alan2.hazirla()
            alan2.yaz("a.py", "ikinci\n")
            klasorler = sorted(k for k in cikti.iterdir() if k.is_dir())
            self.assertEqual(len(klasorler), 2)


class TestCiktiKipiUctanUca(unittest.TestCase):
    def test_ici_kodlayici_writes_only_to_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "def f():\n    return 1\n"}, git=False)
            alan, cikti = cikti_alani(tmp, kaynak)
            hizmet = KodHizmeti(alan=alan, kodlayici_adi="ici")
            sonuc = hizmet.duzenle(
                istek="1 yerine 2",
                dosyalar=["a.py"],
                modele_sor=lambda p: blok("a.py", "    return 1", "    return 2"),
            )
            self.assertEqual(sonuc.degisen, ["a.py"])
            self.assertIsNone(sonuc.commit, "çıktı kipinde commit olmamalı")
            self.assertTrue(sonuc.cikti_klasoru)
            self.assertIn("return 1", (kaynak / "a.py").read_text(), "orijinal aynı")
            uretilen = Path(sonuc.cikti_klasoru) / "a.py"
            self.assertIn("return 2", uretilen.read_text())

    @unittest.skipUnless(GIT_VAR, "git yok")
    def test_aider_touches_only_the_copy_and_never_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            kaynak = depo_kur(tmp, {"a.py": "x = 1\n"})
            once = subprocess.run(
                ["git", "-C", str(kaynak), "rev-parse", "HEAD"],
                capture_output=True, text=True,
            ).stdout.strip()

            kutu = Path(tmp) / "kutu"
            kutu.mkdir()
            yol = kutu / "aider"
            yol.write_text(SAHTE_AIDER, encoding="utf-8")
            yol.chmod(yol.stat().st_mode | stat.S_IEXEC)

            from core.kodlayicilar.aider import AiderKodlayici

            alan, _ = cikti_alani(tmp, kaynak)
            alan.hazirla()
            istek = KodIstegi(
                istek="bir satır ekle", dosyalar=["a.py"], alan=alan,
                modele_sor=lambda p: "",
            )
            istek.model = "qwen2.5-coder:14b"
            eski = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{kutu}{os.pathsep}{eski}"
            try:
                sonuc = AiderKodlayici().duzenle(istek)
            finally:
                os.environ["PATH"] = eski

            self.assertEqual(sonuc.degisen, ["a.py"])
            self.assertEqual((kaynak / "a.py").read_text(), "x = 1\n", "orijinal aynı")
            uretilen = alan.calisma_kok() / "a.py"
            self.assertIn("aider dokundu", uretilen.read_text())

            argv = (alan.calisma_kok() / "aider_argv.txt").read_text()
            self.assertIn("--no-git", argv, "çıktı kipinde git'e bulaşılmamalı")

            sonra = subprocess.run(
                ["git", "-C", str(kaynak), "rev-parse", "HEAD"],
                capture_output=True, text=True,
            ).stdout.strip()
            self.assertEqual(once, sonra, "yeni commit atılmamalı")


if __name__ == "__main__":
    unittest.main()
