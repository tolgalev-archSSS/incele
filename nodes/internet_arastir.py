"""
İnternet Araştır
-----------------
Genel amaçlı web araması. `core/arastirma.py` içindeki `WebKaynagi`
(DuckDuckGo, anahtarsız) o modülde şimdiye kadar yalnızca "hazır çözüm
var mı" ön kontrolünde (Node yazmadan önce) kullanılıyordu — sohbetten
çağrılabilecek genel bir yol yoktu. Bu Node o boşluğu kapatır.

Bölüm 79 — gerçek kullanımda bulunan bir doğruluk sorunu düzeltildi:
aynı isimle birden fazla FARKLI kişi/varlık eşleşince (örn. yaygın bir
isim), model tek birini seçip kesin bilgiymiş gibi sunuyordu — arama
sonuçları aslında 6 farklı "Tolga Tandoğan" LinkedIn profili
gösterirken, cevap tek bir kişiyi anlatıyordu. Artık prompt açıkça
"tek biri değilse hepsini ayır" diyor. Ayrıca `derin` parametresi
eklendi — Dispatcher kullanıcı "derin araştır" gibi bir şey dediğinde
bunu `"evet"` set edebilir, o zaman daha fazla sonuç taranır.

Ağırlık "hafif": tek web isteği + tek özetleme çağrısı, dallanma yok.
"""

from __future__ import annotations

from core.arastirma import WebKaynagi
from core.node import Node, NodeHatasi

AZAMI_SONUC = 5
AZAMI_SONUC_DERIN = 12


class InternetArastir(Node):
    ad = "internet_arastir"
    tetik_ifadesi = (
        "Kullanıcı güncel bir konuyu, kişiyi veya olayı internetten "
        "araştırmak istediğinde."
    )
    aciklama = (
        "Web'de arama yapar (DuckDuckGo, anahtarsız) ve bulduğu "
        "sonuçlara dayanarak kullanıcının sorusunu yanıtlar. Sonuçta "
        "yeterli bilgi yoksa bunu açıkça söyler, uydurmaz. Aynı isimle "
        "birden fazla farklı kişi/varlık eşleşirse hepsini ayrı ayrı "
        "listeler, tek birini seçip kesinmiş gibi sunmaz. Kaynak "
        "linkleri cevabın altında listelenir."
    )
    agirlik = "hafif"
    gerekce = "tek web araması + tek özetleme çağrısı, çok adımlı değil"
    menu = "Araçlar"
    etiket = "İnternet Araştır"
    parametreler = {
        "sorgu": "aranacak konu, kişi ya da soru",
        "derin": (
            "kullanıcı 'derin araştır', 'derinlemesine' gibi bir şey "
            "dediyse 'evet', demediyse boş bırak"
        ),
    }

    def calistir(self, girdi, baglam) -> str:
        sorgu = girdi.parametre("sorgu", girdi.metin).strip()
        if not sorgu:
            raise NodeHatasi("Aranacak sorgu boş.")

        derin = girdi.parametreler.get("derin", "").strip().lower() in (
            "evet", "true", "1", "yes", "e"
        )
        adet = AZAMI_SONUC_DERIN if derin else AZAMI_SONUC

        kaynak = WebKaynagi()
        try:
            adaylar = kaynak.ara(sorgu, adet=adet)
        except Exception as exc:  # ağ hatası, zaman aşımı vb. — şeffaf söyle
            raise NodeHatasi(f"Web araması başarısız: {exc}") from exc

        if not adaylar:
            return f"'{sorgu}' için web aramasında sonuç bulunamadı."

        kaynaklar_metni = "\n".join(
            f"- {a.ad}: {a.aciklama} ({a.link})" for a in adaylar
        )

        derinlik_notu = (
            "Kullanıcı derinlemesine araştırma istedi — elindeki "
            f"{len(adaylar)} sonucun HEPSİNİ değerlendir, ayrıntılı yaz.\n\n"
            if derin else ""
        )

        prompt = (
            f"Kullanıcının sorusu: {sorgu}\n\n"
            f"{derinlik_notu}"
            f"Web aramasından bulunan sonuçlar:\n{kaynaklar_metni}\n\n"
            "Yalnızca bu sonuçlara dayanarak kullanıcının sorusunu Türkçe "
            "yanıtla. İKİ KURAL:\n"
            "1. Sonuçlar AYNI isim/sorguyla eşleşen BİRDEN FAZLA FARKLI "
            "kişi/varlık gösteriyorsa (örn. farklı meslek, şehir, kurum, "
            "kullanıcı adı) bunları TEK bir kişi sanıp birleştirme — "
            "her birini ayrı ayrı, 'birden fazla eşleşme var' diye açıkça "
            "belirterek listele. Hangisinin kullanıcının aradığı olduğu "
            "belirsizse bunu söyle, tahmin etme.\n"
            "2. Sonuçlar yetersizse ya da soruyu karşılamıyorsa bunu açıkça "
            "söyle — uydurma bilgi verme."
        )
        cevap = baglam.modele_sor(prompt)
        return f"{cevap}\n\n🔗 Kaynaklar:\n{kaynaklar_metni}"
