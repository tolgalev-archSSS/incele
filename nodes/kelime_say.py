"""Girilen metni boşluklara göre böler ve geçerli kelime sayısını döndürür. Dosya okumaz veya yazmaz; yalnızca bellekteki metin üzerinde algoritmik işlem yapar."""

from core.node import Node, NodeHatasi


class KelimeSay(Node):
    ad = 'kelime_say'
    tetik_ifadesi = 'Bir metindeki toplam kelime sayısını hesaplamak gerektiğinde.'
    aciklama = 'Girilen metni boşluklara göre böler ve geçerli kelime sayısını döndürür. Dosya okumaz veya yazmaz; yalnızca bellekteki metin üzerinde algoritmik işlem yapar.'
    agirlik = 'hafif'
    gerekce = 'tek adımlı metin ayrıştırma, kapsam girdi uzunluğuna bağlı artabilir'
    tur = 'plugin'
    menu = 'Araçlar'
    parametreler = {'metin': 'kelime sayılacak metin'}

    def calistir(self, girdi, baglam) -> str:
        metin = (girdi.parametreler.get("metin") or girdi.metin or "").strip()
        if not metin:
            raise NodeHatasi("Kelime sayılacak metin boş.")
        return str(len(metin.split()))
