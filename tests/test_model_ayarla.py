"""
Arayüzden model değiştirme testleri — Bölüm 80.

Kullanıcı isteği: "ağır ve hafif model elle arayüzden değişebilmeli."
Terminaldeki `/model hafif|agir <ad>` ile aynı mantık
(`_handle_model_command`), yalnızca HTTP üzerinden.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.arayuz import Arayuz  # noqa: E402
from core.config import Config  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.pipeline import Pipeline  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402


class SahteModel:
    def __init__(self, kurulu=None, liste_patlasin=False):
        self._kurulu = kurulu if kurulu is not None else [
            "qwen2.5-coder:14b", "qwen3-coder:30b", "llava:latest",
        ]
        self._liste_patlasin = liste_patlasin

    def send(self, messages, on_token=None, agirlik="hafif"):
        return "ok"

    def list_available(self):
        if self._liste_patlasin:
            raise RuntimeError("motora erişilemedi")
        return list(self._kurulu)


def _arayuz_kur(tmp, port=0, **model_kwargs):
    cfg_yolu = Path(tmp) / "config.yaml"
    cfg_yolu.write_text(
        "model:\n  hafif: qwen2.5-coder:14b\n  agir: qwen3-coder:30b\n",
        encoding="utf-8",
    )
    ayar_yolu = Path(tmp) / "ayarlar.yaml"
    cfg = Config.load(cfg_yolu, ayar_yolu)
    pipe = Pipeline(SahteModel(**model_kwargs), SessionMemory())
    arayuz = Arayuz(pipeline=pipe, node_defteri=NodeDefteri(), config=cfg, port=port)
    return arayuz, cfg, ayar_yolu


class ModelBilgisiTest(unittest.TestCase):
    def test_mevcut_modelleri_ve_kuruluyu_doner(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _cfg, _ay = _arayuz_kur(tmp)
            veri = arayuz.model_bilgisi()

        self.assertEqual(veri["hafif"], "qwen2.5-coder:14b")
        self.assertEqual(veri["agir"], "qwen3-coder:30b")
        self.assertIn("llava:latest", veri["kurulu"])

    def test_liste_alinamazsa_hata_ama_hafif_agir_yine_de_gelir(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _cfg, _ay = _arayuz_kur(tmp, liste_patlasin=True)
            veri = arayuz.model_bilgisi()

        self.assertIn("hata", veri)
        self.assertEqual(veri["kurulu"], [])
        self.assertEqual(veri["hafif"], "qwen2.5-coder:14b")  # yine de bilinir


class ModelAyarlaTest(unittest.TestCase):
    def test_tam_adla_degistirir_ve_kalici_yazar(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, cfg, ayar_yolu = _arayuz_kur(tmp)
            sonuc = arayuz.model_ayarla("agir", "llava:latest")

            self.assertEqual(
                sonuc, {"tamam": True, "rol": "agir", "model": "llava:latest"}
            )
            self.assertEqual(cfg.agir_model, "llava:latest")  # anında etkili
            self.assertIn("llava:latest", ayar_yolu.read_text())  # kalıcı yazıldı

    def test_kismi_adla_eslesir(self):
        """Kullanıcı 'llava' yazsa da kurulu tam ad 'llava:latest' bulunmalı
        — terminaldeki `_resolve_model_name` ile aynı davranış."""
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, cfg, _ay = _arayuz_kur(tmp)
            sonuc = arayuz.model_ayarla("hafif", "llava")

        self.assertEqual(sonuc["model"], "llava:latest")
        self.assertEqual(cfg.hafif_model, "llava:latest")

    def test_kurulu_olmayan_model_net_hata(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, cfg, _ay = _arayuz_kur(tmp)
            sonuc = arayuz.model_ayarla("hafif", "olmayan-model")

        self.assertIn("hata", sonuc)
        self.assertEqual(cfg.hafif_model, "qwen2.5-coder:14b")  # değişmedi

    def test_gecersiz_rol_reddedilir(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, _cfg, _ay = _arayuz_kur(tmp)
            sonuc = arayuz.model_ayarla("orta", "llava")

        self.assertIn("hata", sonuc)

    def test_hafif_ve_agir_birbirinden_bagimsiz(self):
        with tempfile.TemporaryDirectory() as tmp:
            arayuz, cfg, _ay = _arayuz_kur(tmp)
            arayuz.model_ayarla("agir", "llava")

        self.assertEqual(cfg.agir_model, "llava:latest")
        self.assertEqual(cfg.hafif_model, "qwen2.5-coder:14b")  # dokunulmadı


class ModelApiHttpTest(unittest.TestCase):
    """Gerçek HTTP üzerinden — uçtan uca, tarayıcının konuşacağı yol."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.arayuz, self.cfg, self.ayar_yolu = _arayuz_kur(
            self._tmp.name, port=8894
        )
        self.arayuz.baslat()
        self.addCleanup(self.arayuz.durdur)

    def _cagir(self, yol, govde=None):
        import urllib.request

        url = f"http://127.0.0.1:{self.arayuz.port}{yol}?jeton={self.arayuz.jeton}"
        veri = json.dumps(govde).encode() if govde is not None else None
        istek = urllib.request.Request(
            url, data=veri, headers={"Content-Type": "application/json"}
        )
        return json.loads(urllib.request.urlopen(istek, timeout=5).read())

    def test_get_model_bilgisi(self):
        veri = self._cagir("/api/model")
        self.assertEqual(veri["hafif"], "qwen2.5-coder:14b")

    def test_post_model_degistirir(self):
        sonuc = self._cagir("/api/model", {"rol": "agir", "ad": "llava"})
        self.assertEqual(sonuc["model"], "llava:latest")

        yeniden = self._cagir("/api/model")
        self.assertEqual(yeniden["agir"], "llava:latest")


if __name__ == "__main__":
    unittest.main()
