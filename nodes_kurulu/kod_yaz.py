"""
Kod yazma Node'u — ağır model işi.

Ağırlık gerekçesi Bölüm 15.3'e göre somut: birden fazla dosyaya yazma,
çok adımlı düzenleme, git commit'i. Bu, kod yazan her Node'un ağır
olması gerektiği anlamına GELMEZ (15.2) — bu Node özelinde ağırdır.

Diske yazan ilk Node olduğu için güvenlik sınırı `core/kod_alani.py`
içindedir: yalnızca ayarlı kod dizinine yazar, dizin kirliyse başlamaz,
işten sonra commit atar.
"""

from core.kod_alani import KodAlaniHatasi
from core.node import Node, NodeHatasi


class KodYaz(Node):
    ad = "kod_yaz"
    tetik_ifadesi = "Bir kod dosyasında değişiklik yapmak ya da kod yazmak gerektiğinde."
    aciklama = (
        "Belirtilen dosyalarda istenen kod değişikliğini yapar. Arkasındaki "
        "uygulayıcı değiştirilebilir (kendi minimal halimiz ya da aider). "
        "Yalnızca ayarlı kod dizinine yazar ve işten sonra git commit'i atar."
    )
    agirlik = "agir"
    gerekce = "birden fazla dosyaya yazma, çok adımlı düzenleme, git commit'i"
    menu = "Programcı"
    etiket = "Kod Yaz"
    parametreler = {
        "dosyalar": "düzenlenecek dosya yolları, virgülle ayrılmış",
        "istek": "yapılacak değişikliğin açıklaması (boşsa kullanıcının isteği kullanılır)",
    }

    def calistir(self, girdi, baglam) -> str:
        kod = getattr(baglam, "kod", None)
        if kod is None or kod.alan is None:
            raise NodeHatasi(
                "Kod dizini ayarlanmamış. '/kod dizin <yol>' ile ayarlayın."
            )

        ham = (girdi.parametreler.get("dosyalar") or "").strip()
        if not ham:
            raise NodeHatasi(
                "Hangi dosyalar düzenlenecek belirtilmedi ('dosyalar' parametresi)."
            )
        dosyalar = [p.strip() for p in ham.replace(";", ",").split(",") if p.strip()]

        istek = (girdi.parametreler.get("istek") or girdi.metin or "").strip()
        if not istek:
            raise NodeHatasi("Ne yapılacağı belirtilmedi.")

        try:
            sonuc = kod.duzenle(istek=istek, dosyalar=dosyalar, modele_sor=baglam.modele_sor)
        except KodAlaniHatasi as hata:
            raise NodeHatasi(str(hata)) from hata

        if not sonuc.degisen:
            return f"Değişiklik yapılmadı. {sonuc.ozet}"

        satirlar = [sonuc.ozet, "Değişen dosyalar:"]
        satirlar += [f"  - {d}" for d in sonuc.degisen]
        if sonuc.cikti_klasoru:
            satirlar.append(f"Çıktı: {sonuc.cikti_klasoru}")
            satirlar.append("Orijinal dosyalara dokunulmadı.")
        if sonuc.commit:
            satirlar.append(
                f"Commit: {sonuc.commit} (geri almak için: git revert {sonuc.commit})"
            )
        return "\n".join(satirlar)
