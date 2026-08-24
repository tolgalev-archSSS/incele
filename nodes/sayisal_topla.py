"""Verilen girdiden (metin veya parametre) tüm sayısal değerleri (tamsayı ve ondalıklı dahil) çıkarır ve aritmetik toplamını hesaplar. Negatif sayıları da destekler."""

import re

from core.node import Node, NodeHatasi


class SayisalTopla(Node):
    ad = 'sayisal_topla'
    tetik_ifadesi = 'Bir metindeki veya listedeki sayı değerlerini toplamak gerektiğinde.'
    aciklama = 'Verilen girdiden (metin veya parametre) tüm sayısal değerleri (tamsayı ve ondalıklı dahil) çıkarır ve aritmetik toplamını hesaplar. Negatif sayıları da destekler.'
    agirlik = 'hafif'
    gerekce = 'Regex ile veri ayrıştırma ve basit aritmetik, model yok.'
    tur = 'plugin'
    menu = 'Araçlar'
    etiket = 'Metindeki Sayıları Topla'
    parametreler = {'metin': {'aciklama': 'Toplanacak sayıları içeren metin veya liste', 'tur': 'uzunmetin'}}

    def calistir(self, girdi, baglam) -> str:
        kaynak = (girdi.parametreler.get('metin') or girdi.metin or '').strip()
        if not kaynak:
            raise NodeHatasi('Toplanacak metin veya sayı yok.')
        # Ondalıklı ve negatif sayıları yakalamak için regex
        sayilar = re.findall(r'-?\d+(?:\.\d+)?', kaynak)
        if not sayilar:
            raise NodeHatasi('Girdide tanınan bir sayı bulunamadı.')
        toplam = sum(float(sayi) for sayi in sayilar)
        # Sonucu temiz bir string olarak dön, gereksiz ondalıkları kırpa
        if toplam.is_integer():
            return str(int(toplam))
        return f'{toplam:.4f}'
