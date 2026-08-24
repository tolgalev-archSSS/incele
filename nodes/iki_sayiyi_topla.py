"""Verilen iki metin girdisini sayıya çevirip toplar. Sonucu metin olarak döner. Harici dosya veya model kullanmaz, yalnızca yerel aritmetik işleme dayanır."""

from core.node import Node, NodeHatasi


class IkiSayiyiTopla(Node):
    ad = 'iki_sayiyi_topla'
    tetik_ifadesi = 'İki sayının aritmetik toplamını hesaplamak gerektiğinde.'
    aciklama = 'Verilen iki metin girdisini sayıya çevirip toplar. Sonucu metin olarak döner. Harici dosya veya model kullanmaz, yalnızca yerel aritmetik işleme dayanır.'
    agirlik = 'hafif'
    gerekce = 'tek basit aritmetik işlem, dosya yok, model çağrısı yok'
    tur = 'plugin'
    menu = 'Araçlar'
    etiket = 'İki Sayıyı Topla'
    parametreler = {'sayi_1': 'toplama işleminin ilk değeri', 'sayi_2': 'toplama işleminin ikinci değeri'}

    def calistir(self, girdi, baglam) -> str:
        try:
            s1 = float(girdi.parametre('sayi_1'))
            s2 = float(girdi.parametre('sayi_2'))
        except ValueError:
            raise NodeHatasi('Girdiler geçerli sayı formunda olmalı.')
        toplam = s1 + s2
        # Tamsayı sonucu "7.0" diye döndürmek zincirde ve arayüzde
        # gereksiz gürültü yapar.
        return str(int(toplam)) if float(toplam).is_integer() else str(toplam)
