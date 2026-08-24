# nodes/node_kapsam_belirle.py
#
# Tasarım kaynağı: kararlar.md Bölüm 27.2. node_yaz'dan ÖNCE çalışır;
# gelen "node yaz" isteğinin tek Node'a mı yoksa 2-3 bağımsız Node'a mı
# bölünmesi gerektiğine karar verir. Bölünme gerekiyorsa kullanıcıya
# açıkça söyler ve YenidenPlanla ile Dispatcher'ı yönlendirir.

import json

from core.node import Node, NodeGirdi, NodeBaglam, NodeHatasi, YenidenPlanla

MIN_ALT_GOREV = 2
MAKS_ALT_GOREV = 3


class NodeKapsamBelirle(Node):
    ad = "node_kapsam_belirle"
    tetik_ifadesi = (
        "Bir 'node yaz' isteğinin tek bir Node'a mı yoksa birden fazla "
        "bağımsız Node'a mı bölünmesi gerektiğine karar vermek "
        "gerektiğinde; node_yaz'dan önce çalışır."
    )
    aciklama = (
        "Kullanıcının node yazma isteğini analiz eder: istek tek bir "
        "sorumluluk mu taşıyor, yoksa birbirinden bağımsız 2-3 "
        "sorumluluğa mı ayrılıyor? Bölünmesi gerekiyorsa kullanıcıya "
        "gerekçesiyle bildirir ve YenidenPlanla fırlatarak Dispatcher'ı "
        "her alt görev için ayrı bir node_yaz çağrısına yönlendirir."
    )
    agirlik = "agir"
    gerekce = (
        "1 model çağrısı ama sonucu downstream planı komple "
        "değiştirebilir (YenidenPlanla) — geri dönüşü zor yan etki "
        "riski, dallanma var (bölünsün mü bölünmesin mi)"
    )
    menu = "Programcı"
    etiket = "Kapsam Belirle"

    parametreler = {
        "gorev_tanimi": "kullanıcının orijinal node yazma isteği",
    }

    def calistir(self, girdi: NodeGirdi, baglam: NodeBaglam) -> str:
        gorev = girdi.parametre("gorev_tanimi")

        prompt = (
            "Aşağıdaki 'node yaz' isteğini değerlendir. İstek TEK bir "
            "sorumluluğu mu taşıyor, yoksa birbirinden BAĞIMSIZ 2 ya da "
            "3 sorumluluğa mı bölünmeli? Bölünme önerirken her parçanın "
            "tek başına anlamlı, tek başına test edilebilir bir görev "
            "olmasına dikkat et — yapay bölme yapma, gerçekten bağımsız "
            "değilse tek Node öner.\n\n"
            f"İstek: {gorev}\n\n"
            "JSON döndür: {\"bolunmeli\": true|false, \"sebep\": \"...\", "
            "\"alt_gorevler\": [\"...\", \"...\"]}\n"
            "bolunmeli false ise alt_gorevler boş liste olsun."
        )
        karar = self._json_ayikla(baglam.modele_sor(prompt))

        if not karar.get("bolunmeli"):
            return f"Tek Node yeterli: {karar.get('sebep', '(gerekçe verilmedi)')}"

        alt_gorevler = karar.get("alt_gorevler", [])
        if not (MIN_ALT_GOREV <= len(alt_gorevler) <= MAKS_ALT_GOREV):
            raise NodeHatasi(
                f"bölünme önerildi ama alt görev sayısı {len(alt_gorevler)} "
                f"— {MIN_ALT_GOREV} ile {MAKS_ALT_GOREV} arasında olmalıydı"
            )

        kullaniciya_mesaj = (
            f"Bunun için {len(alt_gorevler)} Node yazmak daha mantıklı: "
            f"{karar.get('sebep', '')}\n"
            + "\n".join(f"  {i+1}. {g}" for i, g in enumerate(alt_gorevler))
        )
        yeni_plan = "\n".join(f"node yaz: {g}" for g in alt_gorevler)
        raise YenidenPlanla(kullaniciya_mesaj, yeni_plan)

    def _json_ayikla(self, metin: str) -> dict:
        try:
            return json.loads(metin)
        except json.JSONDecodeError as e:
            raise NodeHatasi(f"model geçerli JSON döndürmedi: {e}") from e
