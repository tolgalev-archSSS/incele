"""
`resim_metne` (OCR) menüden gerçekten çalışıyor mu — Bölüm 68.

Uzun süre `DEVIR.md`'de "OCR menüden çalıştırılamaz, `/api/node` görsel
yüklemeyi desteklemiyor" diye kayıtlıydı. Bu, yanlış bir varsayımdı:
`resim_metne` bir dosya YOLU parametresi alıyor ve görseli DİSKTEN
kendisi okuyor — HTTP üzerinden görsel yüklenmesine hiç gerek yok,
çünkü Node zaten kullanıcının kendi makinesinde çalışıyor.

Bu test GERÇEK `NodeYurutucu`'yu (gerçek ayrı süreç, B-01) kullanıyor —
yalnızca `model_client` sahte, çünkü bu kutuda görme yeteneği olan bir
model yok. Sahte model, görselin doğru baytlarla, doğru yöntemle
(`gorsel_sor`, `send` değil) alt süreç sınırını gerçekten aştığını
doğruluyor.
"""

import base64
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.arayuz import Arayuz  # noqa: E402
from core.node_defteri import NodeDefteri  # noqa: E402
from core.node_yurutucu import NodeYurutucu  # noqa: E402
from core.pipeline import Pipeline  # noqa: E402
from core.session_memory import SessionMemory  # noqa: E402

# 1x1 şeffaf PNG — gerçek, geçerli, en küçük olası görsel.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8A"
    "AQUBAScY42YAAAAASUVORK5CYII="
)


class SahteGorselModel:
    def __init__(self):
        self.gorsel_cagrisi = None

    def gorsel_sor(self, prompt, resimler, agirlik="hafif"):
        self.gorsel_cagrisi = (prompt, resimler, agirlik)
        return "MERHABA DÜNYA"

    def send(self, *a, **kw):
        raise AssertionError(
            "Görsel yolu send() değil gorsel_sor() çağırmalı — "
            "yanlışlıkla metin yoluna düşmüş."
        )


class OcrMenudenCalismaTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.resim_yolu = Path(self._tmp.name) / "test.png"
        self.resim_yolu.write_bytes(PNG)

        self.model = SahteGorselModel()
        pipe = Pipeline(self.model, SessionMemory())
        yurutucu = NodeYurutucu(
            model_client=self.model, proje_kok=Path(".").resolve(), zaman_asimi=30
        )
        nd = NodeDefteri()
        nd.klasoru_tara(Path("nodes"), oncelik=0)
        self.arayuz = Arayuz(pipeline=pipe, node_defteri=nd, yurutucu=yurutucu, port=0)

    def test_ocr_dosya_yoluyla_menuden_gercekten_calisir(self):
        """
        Gerçek alt süreçten (NodeYurutucu) geçerek: dosya diskten
        okunur, base64'e çevrilir, alt süreç sınırını aşıp ana
        süreçteki gerçek model_client'e ulaşır, sonuç geri döner.
        """
        sonuc = self.arayuz.node_calistir(
            "resim_metne", {"dosya_yolu": str(self.resim_yolu)}
        )

        self.assertEqual(sonuc, {"cikti": "MERHABA DÜNYA"})
        self.assertIsNotNone(self.model.gorsel_cagrisi)
        _prompt, resimler, agirlik = self.model.gorsel_cagrisi
        self.assertEqual(resimler, [base64.b64encode(PNG).decode("ascii")])
        self.assertEqual(
            agirlik, "agir",
            "Bölüm 76: OCR 'agir' modeli kullanmalı — kullanıcılar görme "
            "destekli modeli genelde o yuvaya koyuyor. 'hafif' kalırsa "
            "gerçek kullanımda 400 Bad Request'e yol açar (görme desteği "
            "olmayan bir modele 'images' alanı gönderilir).",
        )

    def test_olmayan_dosya_temiz_hata_verir(self):
        sonuc = self.arayuz.node_calistir(
            "resim_metne", {"dosya_yolu": str(self.resim_yolu) + "_yok"}
        )
        self.assertIn("hata", sonuc)
        self.assertIn("bulunamadı", sonuc["hata"])

    def test_desteklenmeyen_uzanti_temiz_hata_verir(self):
        metin_yolu = Path(self._tmp.name) / "test.txt"
        metin_yolu.write_text("resim değil")
        sonuc = self.arayuz.node_calistir(
            "resim_metne", {"dosya_yolu": str(metin_yolu)}
        )
        self.assertIn("hata", sonuc)
        self.assertIn("Desteklenmeyen", sonuc["hata"])


if __name__ == "__main__":
    unittest.main()
