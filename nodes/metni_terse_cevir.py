"""Kendisine verilen metnin sırasını isteğe göre karakter veya kelime düzeyinde tersine çevirir. Metni dosyaya kaydetmez, harici servise göndermez ve dil modeline sormaz."""

from core.node import Node, NodeHatasi


class MetniTerseCevir(Node):
    ad = 'metni_terse_cevir'
    tetik_ifadesi = 'Bir metni karakter veya kelime bazında tersine çevirmek gerektiğinde.'
    aciklama = 'Kendisine verilen metnin sırasını isteğe göre karakter veya kelime düzeyinde tersine çevirir. Metni dosyaya kaydetmez, harici servise göndermez ve dil modeline sormaz.'
    agirlik = 'hafif'
    gerekce = 'saf string manipülasyonu, tek adım, dosya ve model yok'
    tur = 'plugin'
    menu = 'Araçlar'
    parametreler = {'metin': 'ters çevrilecek metin (boşsa önceki adım kullanılır)', 'kip': {'aciklama': 'ters çevirme düzeyi', 'tur': 'secim', 'secenekler': ['karakter', 'kelime'], 'varsayilan': 'karakter'}}

    def calistir(self, girdi, baglam) -> str:
        metin = (girdi.parametreler.get("metin") or girdi.metin or "").strip()
        if not metin:
            raise NodeHatasi("Ters çevrilecek metin yok.")
        kip = (girdi.parametreler.get("kip") or "karakter").lower()
        if kip == "kelime":
            return " ".join(metin.split()[::-1])
        return metin[::-1]
