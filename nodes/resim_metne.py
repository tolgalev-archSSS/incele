"""Bir görseldeki yazıyı düz metne çevirir (OCR)."""

import base64
from pathlib import Path

from core.node import Node, NodeHatasi

DESTEKLENEN = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
AZAMI_BOYUT = 10 * 1024 * 1024


class ResimMetne(Node):
    ad = "resim_metne"
    tetik_ifadesi = "Bir görseldeki yazıyı düz metne çevirmek gerektiğinde."
    aciklama = (
        "Görseli okuyup içindeki yazıyı düz metin olarak döndürür. "
        "Görme yeteneği olan bir model gerektirir; kurulu değilse "
        "anlaşılır bir hata verir. Harici OCR kütüphanesi kullanmaz."
    )
    agirlik = "agir"
    # NOT: "agir" burada "derin düşünme" için değil, "görme yeteneği
    # gerektiriyor" için seçildi (Bölüm 76). Gövdenin hafif/agir ekseni
    # görev DERİNLİĞİ için tasarlandı, model YETENEĞİ (görme desteği)
    # için ayrı bir kavram yok. Pratikte kullanıcılar görme destekli
    # modeli genelde `agir` yuvasına koyuyor (daha "ağır" bir model
    # olduğu için) — bu Node o kuralı izliyor. `hafif` bırakılsaydı,
    # görme desteği olmayan bir metin modeline `images` alanı
    # gönderilir, Ollama 400 Bad Request ile reddederdi — gerçek
    # kullanımda tam olarak bu yaşandı.
    gerekce = "tek dosya okuma, tek model çağrısı, dallanma yok"
    tur = "plugin"
    menu = "Araçlar"
    etiket = "Resimdeki Yazıyı Oku"
    parametreler = {
        "dosya_yolu": {"aciklama": "okunacak görselin yolu", "tur": "dosya"}
    }

    def calistir(self, girdi, baglam) -> str:
        yol = Path(girdi.parametre("dosya_yolu").strip()).expanduser()

        if not yol.is_file():
            raise NodeHatasi(f"Görsel bulunamadı: {yol}")
        if yol.suffix.lower() not in DESTEKLENEN:
            raise NodeHatasi(
                f"Desteklenmeyen biçim: {yol.suffix or '(uzantısız)'}. "
                f"Beklenen: {', '.join(DESTEKLENEN)}"
            )
        if yol.stat().st_size > AZAMI_BOYUT:
            raise NodeHatasi(
                f"Görsel çok büyük ({yol.stat().st_size // 1024 // 1024} MB). "
                f"Sınır {AZAMI_BOYUT // 1024 // 1024} MB."
            )

        # Görsel, prompt METNİNE gömülmez — modele ayrı bir alanda gider.
        # Base64'ü metnin içine yazmak sessizce başarısız olur: model
        # görseli görmez, uydurmaya başlar.
        veri = base64.b64encode(yol.read_bytes()).decode("ascii")

        try:
            sonuc = baglam.modele_sor(
                "Bu görseldeki tüm yazıyı olduğu gibi düz metin olarak yaz. "
                "Yorum ekleme, çeviri yapma, biçimlendirme uydurma. "
                "Yazı yoksa yalnızca 'YAZI YOK' yaz.",
                resimler=[veri],
            )
        except TypeError as exc:
            raise NodeHatasi(
                "Bu gövde sürümü görsel göndermeyi desteklemiyor."
            ) from exc
        except Exception as exc:
            raise NodeHatasi(
                f"Görsel modele gönderilemedi: {exc}. Görme yeteneği olan "
                "bir model kurulu mu? (ollama pull llava vb.)"
            ) from exc

        sonuc = (sonuc or "").strip()
        if not sonuc:
            raise NodeHatasi("Model boş yanıt verdi.")
        return sonuc
