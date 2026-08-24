"""İşletim sistemine uygun yerleşik komutu tespit ederek ekran görüntüsü alır. Geçici bir dizinde PNG dosyası oluşturur, kaydeder ve sonraki adımların işlemesi için dosya yolunu döndürür. Harici paket veya bağımlılık gerektirmez."""

import os
import platform
import shutil
import tempfile
import subprocess

from core.node import Node, NodeHatasi


class EkranResmiAl(Node):
    ad = 'ekran_resmi_al'
    tetik_ifadesi = 'Ekranın anlık görüntüsünü kaydetmek ve dosya yolu olarak sunmak gerektiğinde.'
    aciklama = 'İşletim sistemine uygun yerleşik komutu tespit ederek ekran görüntüsü alır. Geçici bir dizinde PNG dosyası oluşturur, kaydeder ve sonraki adımların işlemesi için dosya yolunu döndürür. Harici paket veya bağımlılık gerektirmez.'
    agirlik = 'hafif'
    gerekce = 'tek alt işlem çağrısı, geçici dosya oluşturma ve kaydetme'
    tur = 'plugin'
    menu = 'Araçlar'
    etiket = 'Ekran Görüntüsü Al'
    parametreler = {}

    def calistir(self, girdi, baglam) -> str:
        dosya_yolu = os.path.join(tempfile.gettempdir(), "ekran_goruntusu.png")
        sistem = platform.system()
        komut = None
        if sistem == "Darwin":
            komut = ["screencapture", "-x", dosya_yolu]
        elif sistem == "Linux":
            for arac in ["gnome-screenshot", "xfce4-screenshooter", "scrot"]:
                if shutil.which(arac):
                    if arac == "gnome-screenshot":
                        komut = [arac, "-f", dosya_yolu]
                    elif arac == "xfce4-screenshooter":
                        komut = [arac, "-f", dosya_yolu]
                    elif arac == "scrot":
                        komut = [arac, dosya_yolu]
                    break
        if not komut:
            raise NodeHatasi("Sistemde ekran görüntüsü alacak yerleşik bir araç bulunamadı.")
        try:
            subprocess.run(komut, check=True, timeout=5)
        except FileNotFoundError:
            raise NodeHatasi(f"'{komut[0]}' aracı çalıştırılamadı. Lütfen sistemde yüklü olduğunu doğrulayın.")
        except subprocess.TimeoutExpired:
            raise NodeHatasi("Ekran görüntüsü alma işlemi 5 saniyede tamamlanamadı.")
        if not os.path.exists(dosya_yolu):
            raise NodeHatasi("Ekran görüntüsü dosyası oluşturulamadı veya kaydedilemedi.")
        return dosya_yolu
