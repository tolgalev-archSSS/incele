"""Referans Node: bir metin dosyasını okur."""

from pathlib import Path

from core.node import Node, NodeHatasi

AZAMI_BOYUT = 200_000  # karakter


class DosyaOku(Node):
    ad = "dosya_oku"
    tetik_ifadesi = "Bir dosyanın içeriğini okumak gerektiğinde."
    aciklama = (
        "Verilen yoldaki metin dosyasını okur ve içeriğini döndürür. "
        "Çıktısı bir sonraki Node'a girdi olabilir."
    )
    agirlik = "hafif"
    gerekce = "tek dosya okuma, model çağrısı yok, dallanma yok"
    menu = "Araçlar"
    etiket = "Dosya Oku"
    parametreler = {"dosya_yolu": "okunacak dosyanın yolu"}

    def calistir(self, girdi, baglam) -> str:
        yol = Path(girdi.parametre("dosya_yolu")).expanduser()
        if not yol.is_file():
            raise NodeHatasi(f"Dosya bulunamadı: {yol}")
        try:
            icerik = yol.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise NodeHatasi(f"Dosya okunamadı: {exc}") from exc
        if len(icerik) > AZAMI_BOYUT:
            icerik = icerik[:AZAMI_BOYUT] + "\n(...dosyanın devamı kırpıldı...)"
        return icerik
