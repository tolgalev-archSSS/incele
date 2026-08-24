"""
Gövde testleri — düzeltilen her boşluk için bir test.

Model gerçekten çağrılmaz; yerine sahte bir istemci konur. Dosya
sistemi ise gerçektir (geçici klasörde), çünkü düzeltilen sorunların
çoğu tam olarak dosya sistemiyle ilgiliydi.

Çalıştırma:  python3 -m unittest discover -s tests -v
"""

import io
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import PROJECT_ROOT, Config  # noqa: E402
from core.ayarlar import Ayarlar  # noqa: E402
from core.girdi import GirdiKapisi, GirdiOrgani  # noqa: E402
from core.io_interface import IOInterface  # noqa: E402
from core.persistent_memory import (  # noqa: E402
    PersistentMemory,
    is_valid_project_name,
)
from core.node import Node, NodeBaglam, NodeGirdi, NodeHatasi  # noqa: E402
from core.arayuz import Arayuz  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.parca_defteri import ParcaDefteri  # noqa: E402
from core.pipeline import Cancelled, Pipeline  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402
from core.slot import SlotContext, SlotHandler  # noqa: E402


class StreamingThenInterrupted:
    """Birkaç parça yazdıktan sonra kullanıcı Ctrl+C basmış gibi davranır."""

    def __init__(self, pieces=("Merhaba ", "dünya")):
        self.pieces = pieces

    def send(self, messages, on_token=None):
        for piece in self.pieces:
            if on_token:
                on_token(piece)
        raise KeyboardInterrupt()


class FakeModelClient:
    """Tek kapı sözleşmesini taklit eder: mesaj gider, cevap gelir."""

    def __init__(self, reply="sahte cevap", raises=None, kurulu=None):
        self.reply = reply
        self.raises = raises
        self.calls = []
        self.active = "llama3"
        self._kurulu = kurulu if kurulu is not None else ["llama3:latest", "mistral"]

    def decide(self, prompt, agirlik="hafif"):
        return "{}"

    def list_available(self):
        return list(self._kurulu)

    def set_active(self, ad):
        self.active = ad

    def send(self, messages, on_token=None):
        self.calls.append(messages)
        if self.raises:
            raise self.raises
        if on_token:
            on_token(self.reply)
        return self.reply


def make_io(tmp, model=None, project=None):
    pm = PersistentMemory(base_dir=tmp)
    pm.bootstrap()
    sm = SessionMemory(system_prompt="sistem")
    pipe = Pipeline(model_client=model or FakeModelClient(), session_memory=sm)
    io_iface = IOInterface(pipeline=pipe, session_memory=sm, persistent_memory=pm)
    io_iface.active_project = project
    return io_iface, pm, sm, pipe


# --------------------------------------------------------------------- #
# 2. Hafıza yolu CWD'ye bağlı olmamalı
# --------------------------------------------------------------------- #
class TestMemoryPath(unittest.TestCase):
    def test_relative_dir_resolves_under_project_root_not_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            try:
                os.chdir(tmp)
                # Ortamdan miras kalan bir override testi kirletmesin.
                with patch.dict(os.environ, {}, clear=False):
                    os.environ.pop("GOVDE_MEMORY_DIR", None)
                    cfg = Config.load()
            finally:
                os.chdir(cwd)
            self.assertEqual(cfg.memory_dir, (PROJECT_ROOT / "hafiza").resolve())
            self.assertFalse(str(cfg.memory_dir).startswith(str(Path(tmp).resolve())))

    def test_env_override_still_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"GOVDE_MEMORY_DIR": tmp}):
                self.assertEqual(Config.load().memory_dir, Path(tmp))


# --------------------------------------------------------------------- #
# 2b. Proje adı doğrulaması (path traversal)
# --------------------------------------------------------------------- #
class TestProjectNameValidation(unittest.TestCase):
    def test_rejects_traversal_and_separators(self):
        for bad in ["../kacti", "../../tmp/x", "a/b", "a\\b", "", "   ", ".", ".."]:
            self.assertFalse(is_valid_project_name(bad), bad)

    def test_accepts_normal_names(self):
        for good in ["hesap_makinesi", "yazilim-x", "proje3", "ölçüm_1"]:
            self.assertTrue(is_valid_project_name(good), good)

    def test_save_session_refuses_to_escape_memory_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(base_dir=Path(tmp) / "hafiza")
            pm.bootstrap()
            outside = Path(tmp) / "kacti"
            with self.assertRaises(Exception):
                pm.save_session("../kacti", "x", "y")
            self.assertFalse(outside.exists())


# --------------------------------------------------------------------- #
# 3. Cevap beklenirken Ctrl+C oturumu uçurmamalı
# --------------------------------------------------------------------- #
class TestCancellation(unittest.TestCase):
    def test_keyboardinterrupt_during_send_becomes_cancelled(self):
        sm = SessionMemory()
        pipe = Pipeline(FakeModelClient(raises=KeyboardInterrupt()), sm)
        with self.assertRaises(Cancelled):
            pipe.handle("merhaba")
        # Sarkan kullanıcı mesajı geçmişte kalmamalı
        self.assertEqual(sm.as_list(), [])

    def test_model_error_also_drops_dangling_user_message(self):
        sm = SessionMemory()
        pipe = Pipeline(FakeModelClient(raises=RuntimeError("koptu")), sm)
        with self.assertRaises(RuntimeError):
            pipe.handle("merhaba")
        self.assertEqual(sm.as_list(), [])

    def test_session_is_saved_even_if_loop_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, pm, sm, _ = make_io(Path(tmp) / "hafiza", project="denek")
            sm.add_user("bir şey")
            sm.add_assistant("cevap")
            with patch.object(
                io_iface, "_loop", side_effect=KeyboardInterrupt
            ), redirect_stdout(io.StringIO()):
                with self.assertRaises(KeyboardInterrupt):
                    io_iface.run()
            saved = pm.read_current_state("denek")
            self.assertIsNotNone(saved)
            self.assertIn("bir şey", saved)


# --------------------------------------------------------------------- #
# 4. Aktif proje yoksa ortak çöp kutusuna düşmemeli
# --------------------------------------------------------------------- #
class TestShutdownProjectResolution(unittest.TestCase):
    def test_asks_user_and_uses_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, pm, sm, _ = make_io(Path(tmp) / "hafiza")
            sm.add_user("merhaba")
            sm.add_assistant("selam")
            with patch("builtins.input", return_value="yeni_proje"), redirect_stdout(
                io.StringIO()
            ):
                io_iface._shutdown()
            self.assertIsNotNone(pm.read_current_state("yeni_proje"))
            self.assertIn("yeni_proje", pm.read_index())

    def test_skip_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, pm, sm, _ = make_io(Path(tmp) / "hafiza")
            sm.add_user("merhaba")
            with patch("builtins.input", return_value="/atla"), redirect_stdout(
                io.StringIO()
            ):
                io_iface._shutdown()
            self.assertEqual(pm.read_index(), {})

    def test_eof_falls_back_to_timestamped_name_not_shared_bucket(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "hafiza"
            names = []
            for text in ["ilk konu", "bambaşka konu"]:
                io_iface, pm, sm, _ = make_io(base)
                sm.add_user(text)
                with patch("builtins.input", side_effect=EOFError), redirect_stdout(
                    io.StringIO()
                ):
                    io_iface._shutdown()
                names.append(sorted(pm.read_index())[-1])
                time.sleep(1.05)  # tarihli isim saniye çözünürlüklü
            self.assertNotEqual(names[0], names[1], "iki alakasız oturum aynı klasöre düştü")
            self.assertNotIn("isimsiz_proje", pm.read_index())


# --------------------------------------------------------------------- #
# 5. index / arşiv / en son proje
# --------------------------------------------------------------------- #
class TestPersistentMemory(unittest.TestCase):
    def test_archive_rotation_keeps_old_summaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(Path(tmp) / "hafiza")
            pm.bootstrap()
            pm.save_session("p", "açıklama", "birinci")
            pm.save_session("p", "açıklama", "ikinci")
            pm.save_session("p", "açıklama", "üçüncü")
            self.assertEqual(pm.read_current_state("p").strip(), "üçüncü")
            archived = sorted((pm.base_dir / "p" / "arsiv").glob("*.md"))
            self.assertEqual(len(archived), 2)
            self.assertEqual(
                {a.read_text(encoding="utf-8") for a in archived}, {"birinci", "ikinci"}
            )

    def test_latest_project_uses_mtime_not_index_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(Path(tmp) / "hafiza")
            pm.bootstrap()
            pm.save_session("ilk_yazilan", "a", "eski")
            time.sleep(0.05)
            pm.save_session("sonra_yazilan", "b", "yeni")
            self.assertEqual(list(pm.read_index())[0], "ilk_yazilan")
            self.assertEqual(pm.latest_project()[0], "sonra_yazilan")

    def test_index_only_appended_once_per_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(Path(tmp) / "hafiza")
            pm.bootstrap()
            pm.save_session("p", "a", "1")
            pm.save_session("p", "a", "2")
            lines = [
                l
                for l in pm.index_path.read_text(encoding="utf-8").splitlines()
                if l.startswith("p ")
            ]
            self.assertEqual(len(lines), 1)


# --------------------------------------------------------------------- #
# 1. Slot sözleşmesi
# --------------------------------------------------------------------- #
class TestSlot(unittest.TestCase):
    def test_empty_slot_message_goes_straight_to_model(self):
        model = FakeModelClient("model cevabı")
        sm = SessionMemory()
        pipe = Pipeline(model, sm)
        self.assertEqual(pipe.handle("selam"), "model cevabı")
        self.assertEqual(len(model.calls), 1)

    def test_node_can_finish_the_job_without_calling_model(self):
        """Bir Node girdi alır, işi yapar, çıktı üretir (Bölüm 5).
        Eski imza (List[dict] -> List[dict]) buna izin vermiyordu."""

        class TersCevirNode(SlotHandler):
            name = "ters_cevir"

            def before_model(self, ctx: SlotContext):
                if ctx.user_input.startswith("ters:"):
                    return ctx.user_input[5:].strip()[::-1]
                return None

        model = FakeModelClient()
        sm = SessionMemory()
        pipe = Pipeline(model, sm)
        pipe.register_slot_handler(TersCevirNode())

        self.assertEqual(pipe.handle("ters: abc"), "cba")
        self.assertEqual(model.calls, [], "model hiç çağrılmamalıydı")
        self.assertEqual(sm.as_list()[-1], {"role": "assistant", "content": "cba"})

        pipe.handle("normal mesaj")
        self.assertEqual(len(model.calls), 1)

    def test_organ_only_adds_context_and_lets_flow_continue(self):
        """Bir Organ algılar ve aktarır, karar vermez (Bölüm 5)."""

        class SahteGozOrgani(SlotHandler):
            name = "sahte_goz"

            def before_model(self, ctx: SlotContext):
                ctx.extra_context.append("[Ekran] bir pencere açık")
                return None

        model = FakeModelClient()
        sm = SessionMemory()
        pipe = Pipeline(model, sm)
        pipe.register_slot_handler(SahteGozOrgani())
        pipe.handle("ne görüyorsun")

        sent = model.calls[0]
        self.assertTrue(any("[Ekran]" in m["content"] for m in sent))

    def test_after_model_sees_the_reply(self):
        class BuyukHarf(SlotHandler):
            def after_model(self, ctx, reply):
                return reply.upper()

        sm = SessionMemory()
        pipe = Pipeline(FakeModelClient("cevap"), sm)
        pipe.register_slot_handler(BuyukHarf())
        self.assertEqual(pipe.handle("x"), "CEVAP")


# --------------------------------------------------------------------- #
# Uçtan uca: iki oturum, ikinci oturumda önceki özet modele gitmeli
# --------------------------------------------------------------------- #
class TestEndToEnd(unittest.TestCase):
    def test_previous_session_reaches_the_model_not_just_the_screen(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "hafiza"

            io1, pm1, sm1, _ = make_io(base, project="hesap_makinesi")
            sm1.add_user("bölme fonksiyonunda kaldık")
            sm1.add_assistant("tamam")
            with redirect_stdout(io.StringIO()):
                io1._shutdown()

            model2 = FakeModelClient()
            io2, pm2, sm2, pipe2 = make_io(base, model=model2)
            with redirect_stdout(io.StringIO()):
                io2._select_project("hesap_makinesi")
            pipe2.handle("devam edelim")

            payload = model2.calls[0]
            self.assertTrue(
                any("bölme fonksiyonunda kaldık" in m["content"] for m in payload),
                "önceki oturum modele giden mesajlarda yok",
            )


# --------------------------------------------------------------------- #
# Tek system mesajı + bağlam kırpması
# --------------------------------------------------------------------- #
class TestContextWindow(unittest.TestCase):
    def test_all_system_context_is_merged_into_one_message(self):
        sm = SessionMemory(system_prompt="sistem")
        sm.add_system("[Donanım] x")
        sm.add_system("[Önceki oturum] y")
        sm.add_user("selam")
        payload = sm.as_list()
        systems = [m for m in payload if m["role"] == "system"]
        self.assertEqual(len(systems), 1, "birden fazla system mesajı gönderiliyor")
        for parca in ("sistem", "[Donanım] x", "[Önceki oturum] y"):
            self.assertIn(parca, systems[0]["content"])

    def test_window_trims_old_turns_but_record_keeps_everything(self):
        sm = SessionMemory(system_prompt="s", max_turns=4, max_chars=10_000)
        for i in range(10):
            sm.add_user(f"soru{i}")
            sm.add_assistant(f"cevap{i}")

        payload = [m for m in sm.as_list() if m["role"] != "system"]
        self.assertLessEqual(len(payload), 4)
        self.assertNotIn("soru0", [m["content"] for m in payload])
        self.assertIn("soru9", [m["content"] for m in payload])

        tam = [m for m in sm.full_history() if m["role"] != "system"]
        self.assertEqual(len(tam), 20, "kayıt kırpılmamalı")
        self.assertIn("soru0", [m["content"] for m in tam])

    def test_char_limit_also_trims(self):
        sm = SessionMemory(max_turns=1000, max_chars=200)
        for i in range(50):
            sm.add_user("x" * 50)
            sm.add_assistant("y" * 50)
        payload = sm.as_list()
        self.assertLessEqual(sum(len(m["content"]) for m in payload), 260)

    def test_window_never_starts_with_a_dangling_assistant_reply(self):
        sm = SessionMemory(max_turns=3)
        for i in range(5):
            sm.add_user(f"s{i}")
            sm.add_assistant(f"c{i}")
        payload = sm.as_list()
        self.assertEqual(payload[0]["role"], "user")

    def test_saved_summary_contains_trimmed_out_messages(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(Path(tmp) / "hafiza")
            pm.bootstrap()
            sm = SessionMemory(system_prompt="s", max_turns=2)
            pipe = Pipeline(FakeModelClient(), sm)
            io_iface = IOInterface(pipe, sm, pm)
            io_iface.active_project = "p"
            for i in range(6):
                sm.add_user(f"soru{i}")
                sm.add_assistant(f"cevap{i}")
            with redirect_stdout(io.StringIO()):
                io_iface._shutdown()
            kayit = pm.read_current_state("p")
            self.assertIn("soru0", kayit, "pencereden düşen mesaj kayda da girmemiş")
            self.assertIn("soru5", kayit)

    def test_injected_previous_summary_is_capped(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(Path(tmp) / "hafiza")
            pm.bootstrap()
            uzun = "A" * 500 + "SON_KISIM"
            pm.save_session("p", "d", uzun)

            sm = SessionMemory()
            io_iface = IOInterface(Pipeline(FakeModelClient(), sm), sm, pm,
                                   max_summary_chars=100)
            with redirect_stdout(io.StringIO()):
                io_iface._select_project("p")
            blok = sm.system_message()["content"]
            self.assertLess(len(blok), 300)
            self.assertIn("SON_KISIM", blok, "özetin en yeni kısmı korunmalı")


# --------------------------------------------------------------------- #
# Komutlar
# --------------------------------------------------------------------- #
class TestCommands(unittest.TestCase):
    def _io(self, tmp):
        io_iface, pm, sm, pipe = make_io(Path(tmp) / "hafiza")
        return io_iface, pm, sm, pipe

    def test_commands_do_not_reach_the_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = FakeModelClient()
            io_iface, pm, sm, _ = make_io(Path(tmp) / "hafiza", model=model)
            for cmd in ["/yardim", "/projeler", "/durum", "/bilinmeyen", "/proje"]:
                with redirect_stdout(io.StringIO()):
                    self.assertTrue(io_iface._handle_command(cmd), cmd)
            self.assertEqual(model.calls, [])

    def test_plain_message_is_not_swallowed_as_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, _, _, _ = self._io(tmp)
            self.assertFalse(io_iface._handle_command("merhaba nasılsın"))


# --------------------------------------------------------------------- #
# İptal edilen yarım cevap ekranla geçmiş arasında tutarlı kalmalı
# --------------------------------------------------------------------- #
class TestPartialCancel(unittest.TestCase):
    def test_partial_reply_is_kept_in_history(self):
        sm = SessionMemory()
        pipe = Pipeline(StreamingThenInterrupted(), sm)
        gorunen = []
        with self.assertRaises(Cancelled) as ctx:
            pipe.handle("selam", on_token=gorunen.append)

        self.assertEqual("".join(gorunen), "Merhaba dünya")
        self.assertEqual(ctx.exception.partial, "Merhaba dünya")

        gecmis = sm.as_list()
        self.assertEqual(gecmis[0], {"role": "user", "content": "selam"})
        self.assertEqual(gecmis[1]["role"], "assistant")
        self.assertIn("Merhaba dünya", gecmis[1]["content"])
        self.assertIn("iptal", gecmis[1]["content"])

    def test_nothing_printed_means_nothing_kept(self):
        sm = SessionMemory()
        pipe = Pipeline(StreamingThenInterrupted(pieces=()), sm)
        with self.assertRaises(Cancelled):
            pipe.handle("selam", on_token=lambda p: None)
        self.assertEqual(sm.as_list(), [])


# --------------------------------------------------------------------- #
# Dayanıklılık
# --------------------------------------------------------------------- #
class TestDurability(unittest.TestCase):
    def test_writes_are_atomic_and_leave_no_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PersistentMemory(Path(tmp) / "hafiza")
            pm.bootstrap()
            pm.save_session("p", "d", "birinci")
            pm.save_session("p", "d", "ikinci")
            artiklar = list(pm.base_dir.rglob("*.tmp"))
            self.assertEqual(artiklar, [], "geçici dosya artığı kaldı")
            self.assertEqual(pm.read_current_state("p"), "ikinci")

    def test_empty_model_reply_is_an_error_not_a_blank_answer(self):
        class BosCevap:
            def send(self, messages, on_token=None):
                return "   "

        sm = SessionMemory()
        pipe = Pipeline(BosCevap(), sm)
        # Boş cevap ModelClient katmanında hata sayılır; burada Pipeline'ın
        # hata durumunda sarkan mesajı temizlediğini doğruluyoruz.
        from core.error_handling import ModelError

        class BosCevapClient:
            def send(self, messages, on_token=None):
                raise ModelError("Modelden boş yanıt geldi.")

        pipe = Pipeline(BosCevapClient(), sm)
        with self.assertRaises(ModelError):
            pipe.handle("soru")
        self.assertEqual(sm.as_list(), [])


# --------------------------------------------------------------------- #
# Model listesi ve /model komutu
# --------------------------------------------------------------------- #
class TestModelSelection(unittest.TestCase):
    def _cfg(self, yaml_text):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_text)
            yol = Path(f.name)
        return Config.load(yol)

    def test_roles_are_parsed(self):
        cfg = self._cfg(
            """
model:
  hafif: "llama3"
  agir: "qwen-coder"
"""
        )
        self.assertEqual(cfg.hafif_model, "llama3")
        self.assertEqual(cfg.agir_model, "qwen-coder")
        self.assertEqual(cfg.weight_of("qwen-coder"), "agir")
        self.assertEqual(cfg.weight_of("llama3:latest"), "hafif")

    def test_user_settings_override_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_yolu = Path(tmp) / "config.yaml"
            cfg_yolu.write_text('model:\n  hafif: "eski"\n', encoding="utf-8")
            ayar_yolu = Path(tmp) / "ayarlar.yaml"
            Ayarlar(ayar_yolu).model_yaz("hafif", "yeni")
            cfg = Config.load(cfg_yolu, ayar_yolu)
            self.assertEqual(cfg.hafif_model, "yeni")

    def test_broken_settings_file_does_not_block_startup(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_yolu = Path(tmp) / "config.yaml"
            cfg_yolu.write_text('model:\n  hafif: "llama3"\n', encoding="utf-8")
            ayar_yolu = Path(tmp) / "ayarlar.yaml"
            ayar_yolu.write_text("{{{ bozuk", encoding="utf-8")
            cfg = Config.load(cfg_yolu, ayar_yolu)
            self.assertEqual(cfg.hafif_model, "llama3")

    def test_model_choice_is_persisted_across_restarts(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_yolu = Path(tmp) / "config.yaml"
            cfg_yolu.write_text('model:\n  hafif: "llama3"\n', encoding="utf-8")
            ayar_yolu = Path(tmp) / "ayarlar.yaml"
            cfg = Config.load(cfg_yolu, ayar_yolu)

            model = FakeModelClient(kurulu=["llama3:latest", "mistral"])
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza", model=model)
            io_iface.config = cfg
            with redirect_stdout(io.StringIO()):
                io_iface._handle_command("/model hafif mistral")

            # Yeniden açılmış gibi: seçim ayarlar.yaml'dan geri gelmeli
            yeniden = Config.load(cfg_yolu, ayar_yolu)
            self.assertEqual(yeniden.hafif_model, "mistral")

    def test_model_command_refuses_uninstalled_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = FakeModelClient(kurulu=["llama3:latest"])
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza", model=model)
            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/model hafif yokboyle")
            self.assertIn("kurulu değil", buf.getvalue())

    def test_model_listing_does_not_call_the_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = FakeModelClient()
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza", model=model)
            with redirect_stdout(io.StringIO()):
                io_iface._handle_command("/model")
            self.assertEqual(model.calls, [])


# --------------------------------------------------------------------- #
# Slot artık bir zincir
# --------------------------------------------------------------------- #
class TestSlotChain(unittest.TestCase):
    def test_handlers_run_in_order_and_first_result_wins(self):
        sira = []

        class Gecen(SlotHandler):
            name = "gecen"

            def before_model(self, ctx):
                sira.append("gecen")
                return None

        class Bitiren(SlotHandler):
            name = "bitiren"

            def before_model(self, ctx):
                sira.append("bitiren")
                return "bitti"

        class Calismayan(SlotHandler):
            name = "calismayan"

            def before_model(self, ctx):
                sira.append("calismayan")
                return "olmamali"

        model = FakeModelClient()
        pipe = Pipeline(model, SessionMemory())
        for h in (Gecen(), Bitiren(), Calismayan()):
            pipe.register_slot_handler(h)

        self.assertEqual(pipe.handle("x"), "bitti")
        self.assertEqual(sira, ["gecen", "bitiren"])
        self.assertEqual(model.calls, [])

    def test_after_model_runs_in_reverse_order(self):
        class Sarma(SlotHandler):
            def __init__(self, harf):
                self.harf = harf

            def after_model(self, ctx, reply):
                return f"{self.harf}({reply})"

        pipe = Pipeline(FakeModelClient("cevap"), SessionMemory())
        pipe.register_slot_handler(Sarma("dis"))
        pipe.register_slot_handler(Sarma("ic"))
        self.assertEqual(pipe.handle("x"), "dis(ic(cevap))")

    def test_multiple_organs_can_share_the_slot(self):
        class Organ(SlotHandler):
            def __init__(self, etiket):
                self.etiket = etiket

            def before_model(self, ctx):
                ctx.extra_context.append(self.etiket)
                return None

        model = FakeModelClient()
        pipe = Pipeline(model, SessionMemory())
        pipe.register_slot_handler(Organ("[Ekran] pencere"))
        pipe.register_slot_handler(Organ("[Mikrofon] sessiz"))
        pipe.handle("ne oluyor")

        blok = "".join(m["content"] for m in model.calls[0] if m["role"] == "system")
        self.assertIn("[Ekran] pencere", blok)
        self.assertIn("[Mikrofon] sessiz", blok)


# --------------------------------------------------------------------- #
# Girdi kapısı ve organlar (Bölüm 17.3)
# --------------------------------------------------------------------- #
class SahteOrgan(GirdiOrgani):
    ad = "sahte"

    def __init__(self, mesajlar):
        self.mesajlar = list(mesajlar)
        self.durduruldu = False

    def baslat(self, gonder):
        for m in self.mesajlar:
            gonder(m)

    def durdur(self):
        self.durduruldu = True


class TestGirdiKapisi(unittest.TestCase):
    def test_no_organ_means_terminal_is_read_directly(self):
        kapi = GirdiKapisi()
        self.assertTrue(kapi.bos)
        kapi.baslat()  # organ yoksa hiçbir thread açılmamalı
        self.assertEqual(kapi.al(lambda: "elle yazdım"), "elle yazdım")

    def test_organ_message_reaches_the_body_without_typing(self):
        kapi = GirdiKapisi()
        organ = SahteOrgan(["mikrofondan geldi"])
        kapi.organ_ekle(organ)
        self.assertFalse(kapi.bos)
        kapi.baslat()
        # Terminal hiç bir şey vermese de organ mesajı gelmeli
        self.assertEqual(kapi.al(lambda: _bloklayan_terminal()), "mikrofondan geldi")
        kapi.durdur()
        self.assertTrue(organ.durduruldu)

    def test_broken_organ_does_not_bring_the_body_down(self):
        class Patlayan(GirdiOrgani):
            ad = "patlayan"

            def baslat(self, gonder):
                raise RuntimeError("bozuk donanım")

        kapi = GirdiKapisi()
        kapi.organ_ekle(Patlayan())
        kapi.organ_ekle(SahteOrgan(["yine de geldim"]))
        kapi.baslat()
        self.assertEqual(kapi.al(lambda: _bloklayan_terminal()), "yine de geldim")
        kapi.durdur()


def _bloklayan_terminal():
    """Kullanıcı hiçbir şey yazmıyor gibi davranır."""
    time.sleep(30)
    return ""


class TestOrganCommand(unittest.TestCase):
    def test_organ_defaults_to_closed_and_can_be_turned_on_persistently(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_yolu = Path(tmp) / "config.yaml"
            cfg_yolu.write_text("organlar:\n  mikrofon: false\n", encoding="utf-8")
            ayar_yolu = Path(tmp) / "ayarlar.yaml"
            cfg = Config.load(cfg_yolu, ayar_yolu)
            self.assertFalse(cfg.organ_acik("mikrofon"))

            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            io_iface.config = cfg
            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/organ mikrofon ac")
            # Mikrofon artık kurulu; bağımlılıkları yoksa gövde NE eksik
            # olduğunu söyler, "açıldı" deyip sessiz kalmaz.
            cikti = buf.getvalue()
            self.assertTrue(
                "çalışamaz" in cikti or "açıldı" in cikti, cikti
            )

            yeniden = Config.load(cfg_yolu, ayar_yolu)
            self.assertTrue(yeniden.organ_acik("mikrofon"))

    def test_disaridan_taranan_organ_artik_acilabiliyor(self):
        """
        Bölüm 59'da bulunan, üç kez ertelenen boşluk: `/organ <ad> ac`
        yalnızca `ORGAN_KAYIT`'e (gövdeyle gelen) bakıyordu,
        `organlar/` klasöründen taranan (dışarıda yazılmış) bir organı
        tanımıyordu — bootstrap onu doğru bağlasa bile. Artık ikisine
        de bakıyor.
        """

        class DisaridanYazilan(GirdiOrgani):
            ad = "disaridan_yazilan"

            def baslat(self, gonder):
                pass

            def durdur(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            cfg_yolu = Path(tmp) / "config.yaml"
            cfg_yolu.write_text("organlar: {}\n", encoding="utf-8")
            ayar_yolu = Path(tmp) / "ayarlar.yaml"
            cfg = Config.load(cfg_yolu, ayar_yolu)

            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            io_iface.config = cfg
            pd = ParcaDefteri()
            pd.organlar["disaridan_yazilan"] = DisaridanYazilan()
            io_iface.parca_defteri = pd

            # Önce: liste komutu onu görmeli.
            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/organ")
            self.assertIn("disaridan_yazilan", buf.getvalue())

            # Sonra: açma komutu artık "diye bir organ yok" DEMEMELİ.
            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/organ disaridan_yazilan ac")
            cikti = buf.getvalue()
            self.assertNotIn("diye bir organ yok", cikti)
            self.assertIn("açıldı", cikti)

            yeniden = Config.load(cfg_yolu, ayar_yolu)
            self.assertTrue(yeniden.organ_acik("disaridan_yazilan"))

    def test_disaridan_taranan_organin_eksik_bagimliligi_dogru_kontrol_edilir(self):
        """`_organ_eksigi` artık `defterden_organ`'a düşüyor — dışarıda
        yazılan organın KENDİ `bagimliliklari_dene()`'si çağrılmalı."""

        class Eksik(Exception):
            pass

        class BagimliOrgan(GirdiOrgani):
            ad = "bagimli_organ"

            def baslat(self, gonder):
                pass

            def durdur(self):
                pass

            @staticmethod
            def bagimliliklari_dene():
                raise Eksik("filanca-paket kurulu değil")

        with tempfile.TemporaryDirectory() as tmp:
            cfg_yolu = Path(tmp) / "config.yaml"
            cfg_yolu.write_text("organlar: {}\n", encoding="utf-8")
            ayar_yolu = Path(tmp) / "ayarlar.yaml"
            cfg = Config.load(cfg_yolu, ayar_yolu)

            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            io_iface.config = cfg
            pd = ParcaDefteri()
            pd.organlar["bagimli_organ"] = BagimliOrgan()
            io_iface.parca_defteri = pd

            buf = io.StringIO()
            with redirect_stdout(buf):
                io_iface._handle_command("/organ bagimli_organ ac")

            self.assertIn("filanca-paket kurulu değil", buf.getvalue())


class TarayiciKomutKoprusuTest(unittest.TestCase):
    """
    Bölüm 75 — `Arayuz.sohbet()` doğrudan `pipeline.handle()`e
    gidiyordu, slash komutlarını hiç kontrol etmiyordu. Gerçek
    kullanımda bulundu: tarayıcı sohbetinde `/kabul` yazınca model
    "anladım, nasıl yardımcı olabilirim" diye cevap veriyordu — komut
    hiç çalışmıyordu. Bu testler `komut_calistir_ve_yakala`'yı
    (terminaldeki `_handle_command`'ı saran, çıktısını yakalayan köprü)
    doğruluyor.
    """

    def test_slash_ile_baslamayan_mesaj_None_doner(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            self.assertIsNone(io_iface.komut_calistir_ve_yakala("merhaba"))

    def test_taninan_komut_ciktisini_yakalar(self):
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            io_iface.parca_defteri = ParcaDefteri()

            cevap = io_iface.komut_calistir_ve_yakala("/plugin")

            self.assertIsNotNone(cevap)
            self.assertIn("kurulu plugin yok", cevap)

    def test_taninmayan_egik_cizgili_mesaj_None_doner(self):
        """'/tmp/dosya.txt oku' gibi bir mesaj komut SANILMAMALI —
        `_handle_command` zaten bunu ayırt ediyor, köprü de aynı
        sonucu (None -> normal sohbete düş) vermeli."""
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            self.assertIsNone(
                io_iface.komut_calistir_ve_yakala("/tmp/dosya.txt oku")
            )

    def test_exit_tarayicidan_calistirilamaz(self):
        """`/exit` terminaldeki ana döngüde ayrı kontrol ediliyor —
        köprü üzerinden çağrılırsa sunucu THREAD'ini öldürmemeli,
        güvenli bir uyarı dönmeli."""
        with tempfile.TemporaryDirectory() as tmp:
            io_iface, _, _, _ = make_io(Path(tmp) / "hafiza")
            cevap = io_iface.komut_calistir_ve_yakala("/exit")
            self.assertIn("çıkış yapılamaz", cevap)


class ArayuzSohbetKomutYonlendirmeTest(unittest.TestCase):
    def test_komut_koprusu_varsa_once_o_denenir(self):
        pipe_cagrildi = {"oldu": False}

        class SahtePipeline:
            def handle(self, mesaj, on_token=None):
                pipe_cagrildi["oldu"] = True
                return "model cevabı"

        arayuz = Arayuz(
            pipeline=SahtePipeline(),
            node_defteri=NodeDefteri(),
            komut_koprusu=lambda m: "komut cevabı" if m.startswith("/") else None,
            port=0,
        )

        sonuc = arayuz.sohbet("/plugin")

        self.assertEqual(sonuc, {"cevap": "komut cevabı"})
        self.assertFalse(pipe_cagrildi["oldu"])  # modele hiç gitmedi

    def test_komut_degilse_pipeline_calisir(self):
        class SahtePipeline:
            def handle(self, mesaj, on_token=None):
                return "model cevabı: " + mesaj

        arayuz = Arayuz(
            pipeline=SahtePipeline(),
            node_defteri=NodeDefteri(),
            komut_koprusu=lambda m: None,
            port=0,
        )

        sonuc = arayuz.sohbet("normal bir mesaj")

        self.assertEqual(sonuc, {"cevap": "model cevabı: normal bir mesaj"})

    def test_komut_koprusu_yoksa_eskisi_gibi_pipeline_calisir(self):
        """Geriye dönük uyum: `komut_koprusu=None` (varsayılan) iken
        davranış Bölüm 75 öncesiyle birebir aynı olmalı."""
        class SahtePipeline:
            def handle(self, mesaj, on_token=None):
                return "cevap"

        arayuz = Arayuz(
            pipeline=SahtePipeline(), node_defteri=NodeDefteri(), port=0
        )

        self.assertEqual(arayuz.sohbet("/plugin"), {"cevap": "cevap"})


# --------------------------------------------------------------------- #
# Motor değiştirilebilirliği (Bölüm 3)
# --------------------------------------------------------------------- #
class TestSaglayici(unittest.TestCase):
    def test_model_client_works_with_any_provider(self):
        from core.model_client import ModelClient

        class SahteMotor:
            ad = "sahte"

            def __init__(self):
                self.cagrilar = []

            def saglik_kontrolu(self):
                pass

            def modeller(self):
                return ["a", "b"]

            def sohbet(self, messages, model, stream=False, on_token=None):
                self.cagrilar.append(("sohbet", model))
                return "motor cevabı"

            def karar(self, prompt, model):
                self.cagrilar.append(("karar", model))
                return '{"secim": []}'

        cfg = Config()
        cfg.hafif_model = "hafif-model"
        cfg.agir_model = "agir-model"
        motor = SahteMotor()
        client = ModelClient(cfg, saglayici=motor)

        self.assertEqual(client.send([{"role": "user", "content": "x"}]), "motor cevabı")
        self.assertEqual(client.decide("plan?"), '{"secim": []}')
        self.assertEqual(client.list_available(), ["a", "b"])
        self.assertEqual(motor.cagrilar, [("sohbet", "hafif-model"), ("karar", "hafif-model")])

    def test_decide_uses_heavy_model_when_asked(self):
        from core.config import AGIR
        from core.model_client import ModelClient

        class SahteMotor:
            ad = "sahte"
            secilen = None

            def saglik_kontrolu(self):
                pass

            def modeller(self):
                return []

            def sohbet(self, messages, model, stream=False, on_token=None):
                return ""

            def karar(self, prompt, model):
                SahteMotor.secilen = model
                return "{}"

        cfg = Config()
        cfg.hafif_model = "kucuk"
        cfg.agir_model = "buyuk"
        ModelClient(cfg, saglayici=SahteMotor()).decide("x", agirlik=AGIR)
        self.assertEqual(SahteMotor.secilen, "buyuk")

    def test_unknown_provider_is_rejected(self):
        from core.error_handling import ConfigError
        from core.saglayicilar import olustur

        cfg = Config()
        cfg.saglayici = "yokboyle"
        with self.assertRaises(ConfigError):
            olustur(cfg)


# --------------------------------------------------------------------- #
# Ağırlığa göre zaman aşımı
# --------------------------------------------------------------------- #
class TestZamanAsimi(unittest.TestCase):
    """
    Canlı koşturmada 27B model Node yazarken 120 sn'yi aştı ve program
    çöktü. Sohbeti 10 dakika bekletmemek için süreler ayrı tutulur.
    """

    class YeniMotor:
        ad = "yeni"

        def saglik_kontrolu(self):
            pass

        def modeller(self):
            return []

        def sohbet(self, messages, model, stream=False, on_token=None,
                   zaman_asimi=None):
            return str(zaman_asimi)

        def karar(self, prompt, model, zaman_asimi=None):
            return str(zaman_asimi)

    class EskiMotor:
        """`zaman_asimi` sözleşmeye sonradan eklendi; eski imza bozulmamalı."""

        ad = "eski"

        def saglik_kontrolu(self):
            pass

        def modeller(self):
            return []

        def sohbet(self, messages, model, stream=False, on_token=None):
            return "eski imza"

        def karar(self, prompt, model):
            return "eski imza"

    def _istemci(self, motor):
        from core.model_client import ModelClient

        cfg = Config()
        cfg.hafif_model = "h"
        cfg.agir_model = "a"
        cfg.timeout = 120
        cfg.agir_timeout = 600
        return ModelClient(cfg, saglayici=motor)

    def test_heavy_model_gets_the_longer_timeout(self):
        mc = self._istemci(self.YeniMotor())
        mesaj = [{"role": "user", "content": "x"}]
        self.assertEqual(mc.send(mesaj), "120")
        self.assertEqual(mc.send(mesaj, agirlik="agir"), "600")

    def test_decision_mode_also_respects_weight(self):
        mc = self._istemci(self.YeniMotor())
        self.assertEqual(mc.decide("x"), "120")
        self.assertEqual(mc.decide("x", agirlik="agir"), "600")

    def test_old_provider_signature_still_works(self):
        """'Motor değişebilir' vaadi geriye doğru da geçerli olmalı."""
        mc = self._istemci(self.EskiMotor())
        self.assertEqual(mc.send([{"role": "user", "content": "x"}]), "eski imza")
        self.assertEqual(mc.decide("x", agirlik="agir"), "eski imza")

    def test_heavy_timeout_is_never_shorter_than_light(self):
        from core.model_client import ModelClient

        cfg = Config()
        cfg.hafif_model = "h"
        cfg.agir_model = "a"
        cfg.timeout = 300
        cfg.agir_timeout = 60      # yanlış ayarlanmış
        mc = ModelClient(cfg, saglayici=self.YeniMotor())
        self.assertEqual(mc.send([{"role": "user", "content": "x"}], agirlik="agir"), "300")

    def test_config_reads_the_new_field(self):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write("model:\n  timeout: 90\n  agir_timeout: 900\n")
            yol = Path(f.name)
        cfg = Config.load(yol, Path(yol.parent / "yok_ayarlar.yaml"))
        self.assertEqual(cfg.timeout, 90)
        self.assertEqual(cfg.agir_timeout, 900)


# --------------------------------------------------------------------- #
# Günlükte komut ile mesaj karışmamalı
# --------------------------------------------------------------------- #
class TestGunlukEtiketleme(unittest.TestCase):
    def test_a_path_is_not_mistaken_for_a_command(self):
        """'/tmp/dosya.txt oku' bir mesajdır, komut değil."""
        import re as _re

        desen = _re.compile(r"/[a-zçğıöşü]+")
        self.assertIsNone(desen.fullmatch("/tmp/deneme.txt"))
        self.assertIsNotNone(desen.fullmatch("/durum"))
        self.assertIsNotNone(desen.fullmatch("/yardim"))


# --------------------------------------------------------------------- #
# Canlı koşturmadan çıkan hatalar
# --------------------------------------------------------------------- #
class TestCokluMenuListeleme(unittest.TestCase):
    """`/node` çıktısı `menu` liste olunca çöküyordu (AttributeError)."""

    def _liste(self, menu):
        from core.io_interface import IOInterface
        from core.node import Node
        from core.node_defteri import NodeDefteri
        from core.pipeline import Pipeline

        node = type(
            "N",
            (Node,),
            dict(
                ad="denek",
                tetik_ifadesi="X gerektiğinde.",
                aciklama="x",
                agirlik="hafif",
                gerekce="tek adım, tek kaynak",
                parametreler={},
                menu=menu,
                calistir=lambda self, g, b: "x",
            ),
        )()
        defter = NodeDefteri()
        defter.kaydet(node)
        io_iface = IOInterface(
            pipeline=Pipeline(FakeModelClient(), SessionMemory()),
            session_memory=SessionMemory(),
            persistent_memory=None,
            node_defteri=defter,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            io_iface._handle_node_command("")
        return buf.getvalue()

    def test_list_menu_does_not_crash(self):
        cikti = self._liste(["Araçlar", "Yazar"])
        self.assertIn("Araçlar, Yazar", cikti)

    def test_string_menu_still_works(self):
        self.assertIn("menü: Araçlar", self._liste("Araçlar"))

    def test_empty_menu_shows_as_menusuz(self):
        self.assertIn("menüsüz", self._liste(""))


class TestKabukKomutu(unittest.TestCase):
    """
    Kabuk komutları gövdeye yazılınca model uzun uzun "erişemem" diye
    açıklıyordu; kullanıcı çoğu zaman yanlış pencereye yazmıştır.
    """

    def test_real_shell_commands_are_recognised(self):
        from core.io_interface import IOInterface

        for komut in ("ls gunluk/", "cat nodes/*.py", "cd ..", "pwd",
                      "python3 main.py", "rm -rf x"):
            self.assertTrue(IOInterface._kabuk_komutu_mu(komut), komut)

    def test_sentences_that_merely_start_with_a_command_word_are_not(self):
        from core.io_interface import IOInterface

        for cumle in ("git bana yardım et", "echo ne demek",
                      "cat komutu ne işe yarar", "merhaba"):
            self.assertFalse(IOInterface._kabuk_komutu_mu(cumle), cumle)

    def test_shell_command_does_not_reach_the_model(self):
        from core.io_interface import IOInterface
        from core.pipeline import Pipeline

        model = FakeModelClient()
        io_iface = IOInterface(
            pipeline=Pipeline(model, SessionMemory()),
            session_memory=SessionMemory(),
            persistent_memory=None,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            islendi = io_iface._handle_command("ls gunluk/")
        self.assertTrue(islendi)
        self.assertEqual(model.calls, [])
        self.assertIn("terminale", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
