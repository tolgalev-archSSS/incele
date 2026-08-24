"""Verilen klasör yolunda, belirtilen uzantıya sahip dosyaları arar ve tam yollarını satır satır döner. İsteğe bağlı olarak alt klasörlerde de tarama yapabilir. Dosya içeriğine bakmaz veya değiştirmaz; yalnızca sistem dizin sorgusu uygular."""

import os

from core.node import Node, NodeHatasi


class DosyaListele(Node):
    ad = 'dosya_listele'
    tetik_ifadesi = 'Belirtilen klasördeki belirli uzantılı dosyaları aramak ve listelemek gerektiğinde.'
    aciklama = 'Verilen klasör yolunda, belirtilen uzantıya sahip dosyaları arar ve tam yollarını satır satır döner. İsteğe bağlı olarak alt klasörlerde de tarama yapabilir. Dosya içeriğine bakmaz veya değiştirmaz; yalnızca sistem dizin sorgusu uygular.'
    agirlik = 'hafif'
    gerekce = 'tek klasör tarama, dosya yazma yok, model çağrısı yok'
    tur = 'plugin'
    menu = 'Programcı'
    etiket = 'Dosya Ara'
    parametreler = {'klasor': 'aranacak klasörün tam yolu', 'uzanti': 'hedef dosya uzantısı (nokta olmadan, ör: py)', 'alt_klasorler': {'aciklama': 'alt klasörlerde de aransın mı?', 'tur': 'secim', 'secenekler': ['hayır', 'evet'], 'varsayilan': 'hayır'}}

    def calistir(self, girdi, baglam) -> str:
        klasor = girdi.parametre('klasor').strip()
        uzanti = girdi.parametre('uzanti').strip().lstrip('.')
        alt_klasorler = (girdi.parametreler.get('alt_klasorler') or 'hayır').lower() == 'evet'

        if not os.path.isdir(klasor):
            raise NodeHatasi(f'Klasör bulunamadı veya geçersiz: {klasor}')

        bulunanlar = []
        for root, _, dosyalar in os.walk(klasor):
            for i in dosyalar:
                if i.lower().endswith(f'.{uzanti.lower()}'):
                    bulunanlar.append(os.path.join(root, i))
            if not alt_klasorler:
                break

        if not bulunanlar:
            return f'"{uzanti}" uzantılı dosya bu klasörde bulunamadı.'
        return '\n'.join(sorted(bulunanlar))
