"""Referans Node: verilen metni modele özetletir."""

from core.node import Node, NodeHatasi


class MetinOzetle(Node):
    ad = "metin_ozetle"
    tetik_ifadesi = "Bir metni ya da dosya içeriğini özetlemek gerektiğinde."
    aciklama = (
        "Kendisine verilen metni hafif modele özetletir. Zincirde "
        "dosya_oku gibi bir Node'un çıktısını girdi olarak alabilir."
    )
    agirlik = "hafif"
    gerekce = "tek model çağrısı, dosya yazma yok, tek adım"
    menu = ["Araçlar", "Yazar"]
    etiket = "Metni Özetle"
    parametreler = {"metin": "özetlenecek metin (boşsa önceki adımın çıktısı kullanılır)"}

    def calistir(self, girdi, baglam) -> str:
        metin = (girdi.parametreler.get("metin") or girdi.metin or "").strip()
        if not metin:
            raise NodeHatasi("Özetlenecek metin yok.")
        return baglam.modele_sor(
            "Aşağıdaki metni Türkçe ve kısa şekilde özetle. "
            "Yalnızca özeti yaz, başka bir şey ekleme.\n\n" + metin
        )
