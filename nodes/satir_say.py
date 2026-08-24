"""Verilen metindeki satır sayısını hesaplar ve döndürür. Biçimlendirmeye dokunmaz, yalnızca dizgeyi ayırıp sayar."""

from core.node import Node, NodeHatasi


class SatirSay(Node):
    ad = 'satir_say'
    tetik_ifadesi = 'Bir metindeki toplam satır sayısını öğrenmek gerektiğinde.'
    aciklama = 'Verilen metindeki satır sayısını hesaplar ve döndürür. Biçimlendirmeye dokunmaz, yalnızca dizgeyi ayırıp sayar.'
    agirlik = 'hafif'
    gerekce = 'temel dizge ayrıştırma, model çağrısı yok'
    tur = 'plugin'
    parametreler = {'metin': 'satır sayısı hesaplanacak metin'}

    def calistir(self, girdi, baglam) -> str:
        metin = (girdi.parametreler.get("metin") or girdi.metin or "").strip()
        if not metin:
            raise NodeHatasi("Sayılacak metin yok.")
        # Zincirde bir sonraki Node'un girdisi olabilir: cümle değil
        # ham sayı döner. "Toplam satır sayısı: 3" bir sonraki adımı bozar.
        return str(len(metin.splitlines()))
