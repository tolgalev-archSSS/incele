from core.plugin import Plugin


class DersAsistani(Plugin):
    ad = "ders_asistani"
    baslik = "Ders Notu Asistanı"
    aciklama = "Fotoğraftan ders notu çıkarır: OCR + özetleme."
    tetik_ifadesi = (
        "Kullanıcı bir fotoğraftaki ders notunu okunabilir/özet metne "
        "dönüştürmek istediğinde."
    )
    menu = ["Yazar", "Araçlar"]
    arayuz = True
    ust_menu = True
    gerekli_nodelar = ["resim_metne", "metin_ozetle"]
    parametreler = {"klasor": "fotoğrafların bulunduğu klasör"}

    def calistir(self, girdi, baglam) -> str:
        metin = baglam.node_calistir("resim_metne",
                                     {"dosya_yolu": girdi.parametre("klasor")})
        return baglam.node_calistir("metin_ozetle", {"metin": metin})
